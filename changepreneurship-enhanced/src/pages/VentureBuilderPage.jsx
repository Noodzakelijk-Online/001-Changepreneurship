import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router'
import { AlertTriangle, ArrowRight, Check, CheckCircle2, ChevronRight, FileText, Loader2, RefreshCw, Scale, Search, Sparkles } from 'lucide-react'
import apiService from '../services/api'
import { useAuth } from '../contexts/AuthContext'
import { useI18n } from '../contexts/I18nContext'
import LoadedModule from '../components/venture/LoadedModule'
import AgenticBuildWorkspace from '../components/venture/AgenticBuildWorkspace'
import RealityCheckDrawer from '../components/venture/RealityCheckDrawer'
import { foundationsModule, goalsModule } from '../components/venture/builderModules'
import { getDiscoveryResource } from '../components/venture/discoveryKinds'
import { useModuleResource } from '../lib/useModuleResource'
import UnsavedDraftGuard from '../components/layout/UnsavedDraftGuard'
import VentureComponentCoverage from '../components/venture/VentureComponentCoverage'
import VentureComponentHistory from '../components/venture/VentureComponentHistory'
import VentureComponentConnections from '../components/venture/VentureComponentConnections'
import VentureAnalysisInputs from '../components/venture/VentureAnalysisInputs'
import { DiscoveryReview } from '../components/venture/VentureDiscovery'
import EconomicScenarioReview from '../components/venture/EconomicScenarioReview'
import { applyComposedDraft, applyCoverageToDraft, createComponentDrafts, draftFromComponent, editComponentDraft, failComponentDraft, getSuggestedComponent, isBuilderCatalogue, isComponentDraftDirty, reconcileComponentDrafts, unsavedComponentCount } from '../lib/ventureBuilderDrafts'
import { applyConnectionsToAnalysis } from '../lib/componentConnections'
import { INDUSTRY_COMPONENT_PRESENTATION } from '../lib/industryModulesCopy.js'
import './VentureBuilderPage.css'

const COPY = {
  nl: {
    title: 'Bouw aan je venture.', subtitle: 'Eén component tegelijk. De samenhang blijft in beeld.',
    suggestedTitle: 'Aanbevolen volgende stap', suggestedDetail: 'Op basis van wat al is vastgelegd, kun je hierna dit onderdeel bekijken.', suggestedCta: 'Bekijk component',
    refresh: 'Vernieuwen', refreshing: 'Vernieuwen…', components: 'Componenten', foundations: 'Samenhang & fundamenten',
    domain: 'Gebied', allDomains: 'Alle gebieden', search: 'Zoek een component', component: 'Component', choose: 'Kies een component',
    noMatches: 'Geen componenten gevonden.', clearSearch: 'Wis de zoekopdracht', filters: 'Zoeken & filteren', draft: 'Concept', notApplicable: 'Niet van toepassing',
    undefined: 'Nog te definiëren', defined: 'Gedefinieerd', tested: 'Getest', validated: 'Gevalideerd', operating: 'In uitvoering',
    inputs: 'Invullen', review: 'Beoordelen', arrangements: 'Uitgangspunten', question: 'Wat weet je al?',
    hint: 'Geef je beste antwoord van dit moment. Je hoeft nog niet alles te weten.', build: 'Verbind mijn antwoorden', building: 'Antwoorden verbinden…',
    reload: 'Opgeslagen analyse laden (vervangt dit concept)', reloading: 'Opgeslagen analyse laden…',
    unsaved: 'Concept nog niet opgeslagen', unchanged: 'Geen nieuwe wijzigingen', savedStatus: 'Antwoorden opgeslagen',
    localOnly: 'Je concepten blijven bewaard zolang je op deze pagina werkt. Ze zijn nog niet opgeslagen.',
    pageDrafts: count => `${count} ${count === 1 ? 'component heeft' : 'componenten hebben'} niet-opgeslagen wijzigingen.`,
    waiting: 'Hier komt je onderbouwde volgende stap.', waitingDetail: 'Na het verbinden beoordeel je zelf het resultaat.',
    pendingDetail: 'De ingediende antwoorden worden verwerkt. Nieuwere wijzigingen blijven een apart concept.',
    resultTitle: 'Beoordeel je volgende stap', savedAdvice: 'Je antwoorden zijn opgeslagen. Het resultaat is advies, geen bewijs van gereedheid.',
    analysisNeedsReview: 'Deze analyse is gebaseerd op eerdere uitgangspunten. Beoordeel haar opnieuw voordat je erop vertrouwt.', changedFields: 'Gewijzigde onderdelen',
    needInputs: 'Er zijn nog enkele antwoorden nodig', attention: 'Een beslissing vraagt je aandacht', ready: 'Klaar om te beoordelen',
    missing: 'Vul dit aan voordat je beslist', observations: 'Gerapporteerde waarnemingen; niet onafhankelijk geverifieerd. Dit is geen toestemming om te lanceren of op te schalen.',
    nextAction: 'Je volgende actie', metrics: 'Cijfers voor je beslissing', amountIn: 'Bedragen in', oneUnit: 'één eenheid is',
    noPositive: 'Geen oplossing met een positief volume bij deze invoer', notAvailable: 'Niet beschikbaar voor dit scenario',
    scenario: 'Zo lees je dit scenario', moveForward: 'Zo ga je verder', evidence: 'Wat je moet onderbouwen',
    loading: 'Je componenten laden…', loadError: 'Je componenten konden niet worden geladen. Probeer het opnieuw.', retry: 'Opnieuw proberen',
    empty: 'Er zijn nog geen componenten beschikbaar.', emptyDetail: 'Vernieuw de lijst om te controleren of je venture beschikbaar is.',
    paused: 'Rond eerst de huidige bewerking af voordat je van component of tab wisselt.',
    notices: {
      loaded: 'Opgeslagen analyse geladen. Je vorige analyseconcept is vervangen.',
      saved: 'Je antwoorden zijn opgeslagen. Beoordeel hieronder het resultaat.',
      saved_with_new_edits: 'De ingediende antwoorden zijn opgeslagen. Je nieuwere wijzigingen zijn nog niet opgeslagen.',
      coverage_saved: 'Uitgangspunten opgeslagen. De analyse blijft los bewerkbaar.',
      connections_saved: 'Verbanden opgeslagen. Je analyse-antwoorden zijn behouden.',
      facts_changed: 'Er zijn nieuwere componentgegevens. Je concept blijft hier staan. Laad de opgeslagen analyse voordat je opnieuw verbindt.',
      refreshed: 'De lijst is vernieuwd. Bestaande concepten zijn niet vervangen.',
    },
    buildError: 'Deze component kon niet worden opgebouwd. Je concept blijft hier staan.', reloadError: 'Laden is niet gelukt. Je analyseconcept blijft hier staan.',
  },
  en: {
    title: 'Build your venture.', subtitle: 'One component at a time. Keep the connections in view.',
    suggestedTitle: 'Suggested next step', suggestedDetail: 'Based on what is already recorded, this is the next component to review.', suggestedCta: 'Review component',
    refresh: 'Refresh', refreshing: 'Refreshing…', components: 'Components', foundations: 'Connections & foundations',
    domain: 'Area', allDomains: 'All areas', search: 'Find a component', component: 'Component', choose: 'Choose a component',
    noMatches: 'No components found.', clearSearch: 'Clear search', filters: 'Search & filter', draft: 'Draft', notApplicable: 'Not applicable',
    undefined: 'Needs definition', defined: 'Defined', tested: 'Tested', validated: 'Validated', operating: 'Operating',
    inputs: 'Your inputs', review: 'Review', arrangements: 'Starting points', question: 'What do you know already?',
    hint: 'Write the current best answer. It is okay not to know everything yet.', build: 'Connect my answers', building: 'Connecting answers…',
    reload: 'Reload saved analysis (replaces this draft)', reloading: 'Reloading saved analysis…',
    unsaved: 'Draft not yet saved', unchanged: 'No new changes', savedStatus: 'Answers saved',
    localOnly: 'Drafts stay here while you work on this page. They are not yet saved.',
    pageDrafts: count => `${count} ${count === 1 ? 'component has' : 'components have'} unsaved changes.`,
    waiting: 'Your grounded next step will appear here.', waitingDetail: 'After connecting your answers, you review the result yourself.',
    pendingDetail: 'Your submitted answers are being processed. Any newer edits remain a separate draft.',
    resultTitle: 'Review your next step', savedAdvice: 'Your answers are saved. The result is advice, not evidence of readiness.',
    analysisNeedsReview: 'This analysis uses earlier assumptions. Review it again before relying on it.', changedFields: 'Changed areas',
    needInputs: 'A few inputs are still needed', attention: 'A decision needs your attention', ready: 'Ready to review',
    missing: 'Add these before deciding', observations: 'Reported observations; not independently verified. This is not permission to launch or scale.',
    nextAction: 'Your next action', metrics: 'Your decision metrics', amountIn: 'Amounts in', oneUnit: 'one unit is',
    noPositive: 'No positive-volume solution at these inputs', notAvailable: 'Not available for this scenario',
    scenario: 'How to read this scenario', moveForward: 'How to move it forward', evidence: 'What to validate',
    loading: 'Loading your components…', loadError: 'Your components could not be loaded. Please try again.', retry: 'Try again',
    empty: 'No components are available yet.', emptyDetail: 'Refresh the list to check whether your venture is available.',
    paused: 'Finish the current operation before switching components or tabs.',
    notices: {
      loaded: 'Saved analysis loaded. Your previous analysis draft was replaced.',
      saved: 'Your answers are saved. Review the result below.',
      saved_with_new_edits: 'Your submitted answers are saved. Your newer edits are not yet saved.',
      coverage_saved: 'Starting points saved. Your analysis remains separately editable.',
      connections_saved: 'Connections saved. Your analysis answers were preserved.',
      facts_changed: 'Newer component facts are available. Your draft is still here. Reload the saved analysis before connecting again.',
      refreshed: 'The list was refreshed. Existing drafts were not replaced.',
    },
    buildError: 'Could not build this component. Your draft is still here.', reloadError: 'Could not reload. Your analysis draft is still here.',
  },
}

function componentStatus(component, draft, copy) {
  if (isComponentDraftDirty(draft)) return copy.draft
  if (component.state?.applicability === 'not_applicable') return copy.notApplicable
  const maturity = component.state?.maturity_level
  return !maturity || maturity === 'unknown' ? copy.undefined : copy[maturity] || maturity.replace(/_/g, ' ')
}

function ResultPanel({ result, pending, copy, componentId, locale, discoveryKind, analysisReview }) {
  if (pending) return <div className="cp-builder-result-empty" aria-live="polite">
    <Loader2 className="cp-builder-spinner" aria-hidden="true" /><h3>{copy.building}</h3><p>{copy.pendingDetail}</p>
  </div>
  const reviewNotice = analysisReview?.status === 'needs_review'
    ? <section className="cp-builder-stale" role="status" data-testid="analysis-needs-review">
      <p>{copy.analysisNeedsReview}</p>
      {analysisReview.changed_fields?.length > 0 && <><strong>{copy.changedFields}</strong><ul>{analysisReview.changed_fields.map(field => <li key={field}>{field.replace(/_/g, ' ')}</li>)}</ul></>}
    </section>
    : null
  if (!result) return <>{reviewNotice}<div className="cp-builder-result-empty" aria-live="polite">
    <FileText aria-hidden="true" /><h3>{copy.waiting}</h3><p>{copy.waitingDetail}</p>
  </div></>
  const needsInput = result.status === 'needs_input'
  const needsAttention = needsInput || result.status === 'needs_review'
  const metrics = componentId === 'economic_model' ? [] : Object.entries(result.calculated_metrics || {})
  return <div className="cp-builder-result" data-testid="venture-builder-result">
    <header><h3>{copy.resultTitle}</h3><p>{copy.savedAdvice}</p></header>
    {reviewNotice}
    <section aria-live="polite" className={`cp-builder-decision ${needsAttention ? 'is-attention' : 'is-ready'}`}>
      {needsAttention ? <AlertTriangle aria-hidden="true" /> : <CheckCircle2 aria-hidden="true" />}
      <div><h4>{needsInput ? copy.needInputs : needsAttention ? copy.attention : copy.ready}</h4><p>{result.decision}</p>
        {result.missing_inputs?.length > 0 && <div className="cp-builder-missing"><h5>{copy.missing}</h5><ul>{result.missing_inputs.map(input => <li key={input}>{input}</li>)}</ul></div>}
        {Object.entries(result.field_errors || {}).map(([key, message]) => <p key={key} className="cp-builder-field-error">{key.replace(/_/g, ' ')}: {message}</p>)}
        {result.experiment_outcome && <p className="cp-builder-disclaimer">{copy.observations}</p>}
      </div>
    </section>
    {result.action_card && <section className="cp-builder-next-action"><h4>{copy.nextAction}</h4><p className="cp-builder-action-title">{result.action_card.title}</p><p>{result.action_card.why_now}</p></section>}
    {metrics.length > 0 && <section className="cp-builder-result-section"><h4>{copy.metrics}</h4>
      {result.metric_context ? <p>{result.metric_context}</p> : result.scenario_currency ? <p>{copy.amountIn} {result.scenario_currency}{result.scenario_unit ? `; ${copy.oneUnit} ${result.scenario_unit}` : ''}{result.scenario_period ? `; ${result.scenario_period}` : ''}.</p> : null}
      <dl className="cp-builder-metrics">{metrics.map(([key, value]) => <div key={key}><dt>{result.metric_labels?.[key] || key.replace(/_/g, ' ')}</dt><dd>{value ?? result.metric_notes?.[key] ?? (key === 'minimum_whole_units_to_cover_costs' ? copy.noPositive : copy.notAvailable)}</dd></div>)}</dl>
    </section>}
    {result.goal_review && <LoadedModule resource={goalsModule} testId="goals-review-module">{({ GoalReview }) => <GoalReview review={result.goal_review} />}</LoadedModule>}
    {componentId === 'economic_model' && <EconomicScenarioReview result={result} locale={locale} />}
    <DiscoveryReview review={result.discovery_review} expectedKind={discoveryKind} />
    {result.analysis_notes?.length > 0 && <details className="cp-builder-scenario"><summary>{copy.scenario}</summary><ul>{result.analysis_notes.map(note => <li key={note}>{note}</li>)}</ul></details>}
    <div className="cp-builder-follow-through">
      {(result.build_steps || []).length > 0 && <section className="cp-builder-result-section"><h4>{copy.moveForward}</h4><ol className="cp-builder-build-steps">{result.build_steps.map((step, index) => <li key={step}><span aria-hidden="true">{index + 1}</span>{step}</li>)}</ol></section>}
      {result.evidence_request && <section className="cp-builder-result-section"><h4>{copy.evidence}</h4><p>{result.evidence_request}</p></section>}
    </div>
  </div>
}

function findBlueprintSubnodes(treeData, componentId) {
  if (!treeData || !componentId) return []
  const allNodes = [
    ...(treeData.tracks?.founder?.nodes || []),
    ...(treeData.tracks?.business?.nodes || []),
  ]
  const hits = []
  for (const node of allNodes) {
    for (const sub of node.subnodes || []) {
      const comps = sub.linked_components || sub.venture_component_ids || []
      if (comps.includes(componentId)) hits.push(sub)
    }
  }
  return hits
}

function BuilderWorkspace() {
  const { locale } = useI18n()
  const copy = locale === 'nl' ? COPY.nl : COPY.en
  const [catalogue, setCatalogue] = useState(() => {
    const cached = apiService.peekCache?.('/v1/venture-builder/components')
    return cached?.success && isBuilderCatalogue(cached.data) ? cached.data : null
  })
  const [nextFocusId, setNextFocusId] = useState(() => {
    const cached = apiService.peekCache?.('/v1/venture-builder/components')
    return cached?.success && isBuilderCatalogue(cached.data) ? cached.data.summary?.next_focus || null : null
  })
  const [selectedId, setSelectedId] = useState(() => {
    const cached = apiService.peekCache?.('/v1/venture-builder/components')
    return cached?.success && isBuilderCatalogue(cached.data) ? cached.data.components[0]?.id || null : null
  })
  const [selectedDomain, setSelectedDomain] = useState(() => {
    const cached = apiService.peekCache?.('/v1/venture-builder/components')
    return cached?.success && isBuilderCatalogue(cached.data) ? cached.data.components[0]?.phase || '' : ''
  })
  const [query, setQuery] = useState('')
  const [filtersOpen, setFiltersOpen] = useState(false)
  const [drafts, setDrafts] = useState({})
  const [loading, setLoading] = useState(() => {
    const cached = apiService.peekCache?.('/v1/venture-builder/components')
    return !(cached?.success && isBuilderCatalogue(cached.data))
  })
  const [loadError, setLoadError] = useState(null)
  const [loadAttempt, setLoadAttempt] = useState(0)
  const [building, setBuilding] = useState(false)
  const [reloading, setReloading] = useState(false)
  const [refreshing, setRefreshing] = useState(false)
  const [managing, setManaging] = useState(false)
  const [managementDirty, setManagementDirty] = useState(false)
  const [managementBusy, setManagementBusy] = useState(false)
  const [connecting, setConnecting] = useState(false)
  const [connectionsDirty, setConnectionsDirty] = useState(false)
  const [connectionsBusy, setConnectionsBusy] = useState(false)
  const [foundationRevision, setFoundationRevision] = useState(0)
  const [foundationDirty, setFoundationDirty] = useState(false)
  const [foundationBusy, setFoundationBusy] = useState(false)
  const [activeTab, setActiveTab] = useState('components')
  const [foundationVisited, setFoundationVisited] = useState(false)
  const [pageNotice, setPageNotice] = useState('')
  const [journeyContext, setJourneyContext] = useState(null)
  const [ventureTree, setVentureTree] = useState(null)
  const [agenticBuildOpen, setAgenticBuildOpen] = useState(false)
  const [realityDrawerOpen, setRealityDrawerOpen] = useState(false)
  const [realityChecks, setRealityChecks] = useState(null)
  const formRevision = useRef(0)
  const live = useRef(true)
  const catalogueRef = useRef(catalogue)
  catalogueRef.current = catalogue
  const localizeComponent = useCallback(component => component?.id === 'industry_modules'
    ? { ...component, ...INDUSTRY_COMPONENT_PRESENTATION[locale === 'nl' ? 'nl' : 'en'] }
    : component, [locale])

  useEffect(() => {
    live.current = true
    return () => { live.current = false; formRevision.current += 1 }
  }, [])
  useEffect(() => {
    let active = true
    apiService.get('/v1/journey/context')
      .then(res => {
        if (!active || !live.current) return
        if (res?.success && res.data) setJourneyContext(res.data)
      })
      .catch(() => null)
    apiService.getVentureTree()
      .then(res => {
        if (!active || !live.current) return
        if (res?.success && res.data) setVentureTree(res.data)
      })
      .catch(() => null)
    return () => { active = false }
  }, [])
  useEffect(() => {
    const controller = new AbortController()
    if (!catalogueRef.current) setLoading(true)
    setLoadError(null)
    apiService.get('/v1/venture-builder/components', { signal: controller.signal }).then(response => {
      if (controller.signal.aborted || !live.current) return
      if (response.success && isBuilderCatalogue(response.data)) {
        const first = response.data.components[0]
        setCatalogue(response.data)
        setNextFocusId(response.data.summary?.next_focus || null)
        setDrafts(current => Object.keys(current).length ? reconcileComponentDrafts(current, response.data.components) : createComponentDrafts(response.data.components))
        setSelectedId(current => current || first?.id || null)
        setSelectedDomain(current => current || first?.phase || '')
      } else if (!catalogueRef.current) {
        setLoadError(response.error || 'unavailable')
      }
      setLoading(false)
    })
    return () => controller.abort()
  }, [loadAttempt])

  const selected = useMemo(() => localizeComponent(catalogue?.components.find(component => component.id === selectedId) || null), [catalogue, selectedId, localizeComponent])
  const suggestedComponent = useMemo(() => localizeComponent(getSuggestedComponent(catalogue?.components, nextFocusId, selectedId)), [catalogue, nextFocusId, selectedId, localizeComponent])
  const domains = useMemo(() => [...new Set((catalogue?.components || []).map(component => component.phase))], [catalogue])
  const visibleComponents = useMemo(() => {
    const terms = query.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean)
    return (catalogue?.components || []).map(localizeComponent).filter(component => (!selectedDomain || component.phase === selectedDomain)
      && terms.every(term => `${component.title} ${component.phase} ${component.outcome || ''}`.toLocaleLowerCase().includes(term)))
  }, [catalogue, query, selectedDomain, localizeComponent])
  const draft = drafts[selectedId]
  const discoveryInput = selected?.inputs.find(input => input.kind === 'discovery_register')
  const discoveryResource = discoveryInput ? getDiscoveryResource(discoveryInput.register_type) : null
  const discoveryModule = useModuleResource(discoveryResource)
  const needsGoalsModule = selected?.inputs.some(input => input.kind === 'goal_register')
  const goalModule = useModuleResource(needsGoalsModule ? goalsModule : null)
  const editorReady = (!discoveryInput || (Boolean(discoveryResource) && discoveryModule.status === 'ready')) && (!needsGoalsModule || goalModule.status === 'ready')
  const unsavedCount = unsavedComponentCount(drafts)
  const hasUnsaved = unsavedCount > 0 || managementDirty || connectionsDirty || foundationDirty
  const navigationPaused = managing || connecting || building || reloading || refreshing || foundationBusy
  const operationPending = building || reloading || refreshing || foundationBusy || managementBusy || connectionsBusy
  const dirty = isComponentDraftDirty(draft)
  const journeySeed = selected ? journeyContext?.venture_builder_seed?.[selected.id] || null : null
  const seedEntries = Object.entries(journeySeed?.items || {})
  const sourcePhaseRoute = (() => {
    const lower = String(journeySeed?.source_phase || '').toLowerCase()
    if (lower.includes('phase 1')) return '/assessment/self-discovery-assessment'
    if (lower.includes('phase 2')) return '/assessment/idea-discovery'
    if (lower.includes('phase 3')) return '/assessment/market-research'
    if (lower.includes('phase 4')) return '/assessment/business-pillars'
    if (lower.includes('phase 5')) return '/assessment/product-concept-testing'
    if (lower.includes('phase 6')) return '/assessment/business-development'
    if (lower.includes('phase 7')) return '/assessment/business-prototype-testing'
    return '/assessment/self-discovery-assessment'
  })()
  const mobileComponents = filtersOpen ? visibleComponents : catalogue?.components || []
  useEffect(() => {
    if (!hasUnsaved) return undefined
    const warnBeforeLeaving = event => { event.preventDefault(); event.returnValue = '' }
    window.addEventListener('beforeunload', warnBeforeLeaving)
    return () => window.removeEventListener('beforeunload', warnBeforeLeaving)
  }, [hasUnsaved])

  const selectComponent = component => {
    if (navigationPaused || !component) return
    formRevision.current += 1; setSelectedId(component.id); setPageNotice('')
  }
  const editInput = (key, value) => {
    formRevision.current += 1
    setDrafts(current => ({ ...current, [selectedId]: editComponentDraft(current[selectedId], key, value) }))
  }
  const changeManagement = open => {
    setManagementDirty(false); setManaging(open)
  }
  const changeConnections = open => {
    setConnectionsDirty(false); setConnecting(open)
  }
  const connectionVersionObserved = (componentId, version) => {
    setDrafts(current => {
      const previous = current[componentId]
      if (!previous || previous.baseVersion === version || previous.stale) return current
      return { ...current, [componentId]: { ...previous, stale: true, result: null, notice: 'facts_changed' } }
    })
  }
  const connectionsSaved = (component, baseVersion) => {
    formRevision.current += 1
    setConnectionsDirty(false)
    setCatalogue(current => ({ ...current, components: current.components.map(item => item.id === component.id ? component : item) }))
    setDrafts(current => ({ ...current, [component.id]: applyConnectionsToAnalysis(current[component.id], component, baseVersion) }))
    setFoundationRevision(current => current + 1)
  }
  const coverageSaved = (component, baseVersion) => {
    formRevision.current += 1
    setManagementDirty(false)
    setCatalogue(current => ({ ...current, components: current.components.map(item => item.id === component.id ? component : item) }))
    setDrafts(current => ({ ...current, [component.id]: applyCoverageToDraft(current[component.id], component, baseVersion) }))
    setFoundationRevision(current => current + 1)
  }
  const buildComponent = async event => {
    event.preventDefault()
    if (!selected || navigationPaused || draft.stale || !editorReady) return
    const componentId = selected.id
    const submittedRevision = formRevision.current
    setBuilding(true)
    setDrafts(current => ({ ...current, [componentId]: { ...current[componentId], error: null, notice: '' } }))
    const response = await apiService.post(`/v1/venture-builder/components/${componentId}/compose`, { inputs: draft.values, base_version: draft.baseVersion })
    if (!live.current) return
    if (response.success && response.data?.component?.id === componentId) {
      setDrafts(current => ({ ...current, [componentId]: applyComposedDraft(current[componentId], response.data, formRevision.current === submittedRevision) }))
      setCatalogue(current => ({ ...current, components: current.components.map(component => component.id === componentId ? response.data.component : component) }))
      setNextFocusId(response.data.next_focus || null)
      setFoundationRevision(current => current + 1)
    } else setDrafts(current => ({ ...current, [componentId]: failComponentDraft(current[componentId], response.error || copy.buildError, response.status, response.data?.conflict_kind) }))
    setBuilding(false)
  }
  const reloadAnalysis = async () => {
    if (!selected || navigationPaused) return
    const componentId = selected.id
    const revision = ++formRevision.current
    setReloading(true)
    const response = await apiService.get('/v1/venture-builder/components')
    if (!live.current || revision !== formRevision.current) return
    const valid = response.success && isBuilderCatalogue(response.data)
    const component = valid && response.data.components.find(item => item.id === componentId)
    if (component) {
      setCatalogue(response.data); setNextFocusId(response.data.summary?.next_focus || null)
      setDrafts(current => ({ ...reconcileComponentDrafts(current, response.data.components), [componentId]: { ...draftFromComponent(component), notice: 'loaded' } }))
      setFoundationRevision(current => current + 1)
    } else setDrafts(current => ({ ...current, [componentId]: failComponentDraft(current[componentId], response.error || copy.reloadError, response.status) }))
    setReloading(false)
  }
  const refreshCatalogue = async () => {
    if (navigationPaused) return
    setRefreshing(true); setPageNotice(''); setLoadError(null)
    const response = await apiService.get('/v1/venture-builder/components')
    if (!live.current) return
    if (response.success && isBuilderCatalogue(response.data)) {
      setCatalogue(response.data); setNextFocusId(response.data.summary?.next_focus || null); setDrafts(current => reconcileComponentDrafts(current, response.data.components))
      if (!selectedId && response.data.components.length) { setSelectedId(response.data.components[0].id); setSelectedDomain(response.data.components[0].phase) }
      setPageNotice('refreshed'); setFoundationRevision(current => current + 1)
    } else setLoadError(response.error || 'unavailable')
    setRefreshing(false)
  }
  const changeTab = tab => {
    if (navigationPaused) return
    if (tab === 'foundations') setFoundationVisited(true)
    setActiveTab(tab)
  }
  const handleTabKey = event => {
    if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key) || navigationPaused) return
    event.preventDefault()
    const next = event.key === 'Home' ? 'components' : event.key === 'End' ? 'foundations' : activeTab === 'components' ? 'foundations' : 'components'
    changeTab(next); document.getElementById(`builder-tab-${next}`)?.focus()
  }

  if (loading) return <div className="cp-builder cp-builder-loading" role="status"><Loader2 className="cp-builder-spinner" aria-hidden="true" />{copy.loading}</div>
  if (loadError && !catalogue) return <section className="cp-builder cp-builder-unavailable"><AlertTriangle aria-hidden="true" /><h1>{copy.loadError}</h1>{loadError !== 'unavailable' && <p role="alert">{loadError}</p>}<button className="cp-builder-button" type="button" onClick={() => setLoadAttempt(current => current + 1)}>{copy.retry}</button></section>
  return <div className="cp-builder" data-testid="venture-builder-page">
    <UnsavedDraftGuard when={hasUnsaved || operationPending} busy={operationPending} />
    <header className="cp-builder-header">
      <div><h1>{copy.title}</h1><p>{copy.subtitle}</p></div>
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          className="cp-builder-button"
          data-testid="builder-agentic-build-trigger"
          aria-expanded={agenticBuildOpen}
          onClick={() => setAgenticBuildOpen(current => !current)}
        >
          <Sparkles aria-hidden="true" />
          <span>{locale === 'nl' ? 'Bouw mijn lanceerpakket' : 'Build My Launch Package'}</span>
        </button>
        <button
          type="button"
          className="cp-builder-button cp-builder-button-secondary"
          data-testid="builder-reality-check-badge"
          onClick={() => setRealityDrawerOpen(true)}
        >
          <Scale aria-hidden="true" />
          <span>
            {locale === 'nl' ? 'Rekencheck (0 credits)' : 'Reality-Check (0 credits)'}
            {realityChecks?.blocking_count > 0 ? ` · ${realityChecks.blocking_count} ${locale === 'nl' ? 'blokkerend' : 'blocking'}` : ''}
          </span>
        </button>
        <button className="cp-builder-button cp-builder-button-secondary" type="button" onClick={refreshCatalogue} disabled={navigationPaused}><RefreshCw className={refreshing ? 'cp-builder-spinner' : ''} aria-hidden="true" />{refreshing ? copy.refreshing : copy.refresh}</button>
      </div>
    </header>
    {agenticBuildOpen && (
      <div className="mb-5">
        <AgenticBuildWorkspace
          entityTrack={journeyContext?.entity_track || null}
          onOpenRealityCheck={rc => { if (rc) setRealityChecks(rc); setRealityDrawerOpen(true) }}
          onRealityChecksUpdated={rc => setRealityChecks(rc)}
        />
      </div>
    )}
    <RealityCheckDrawer
      open={realityDrawerOpen}
      onClose={() => setRealityDrawerOpen(false)}
      realityChecks={realityChecks}
      entityTrack={journeyContext?.entity_track || 'COMMERCIAL'}
    />
    {loadError && <p className="cp-builder-error" role="alert">{loadError === 'unavailable' ? copy.loadError : loadError}</p>}
    {pageNotice && <p className="cp-builder-notice" role="status">{copy.notices[pageNotice]}</p>}
    {unsavedCount > 0 && <p className="cp-builder-draft-notice"><span className="cp-builder-draft-dot" aria-hidden="true" />{copy.pageDrafts(unsavedCount)} <span>{copy.localOnly}</span></p>}
    {suggestedComponent && <section className="cp-builder-recommendation" aria-label={copy.suggestedTitle}>
      <div><h2>{copy.suggestedTitle}</h2><p>{copy.suggestedDetail}</p></div>
      <button type="button" className="cp-builder-button cp-builder-button-secondary" disabled={navigationPaused} onClick={() => { selectComponent(suggestedComponent); setSelectedDomain(suggestedComponent.phase); setQuery('') }}>
        {copy.suggestedCta}: {suggestedComponent.title}<ArrowRight aria-hidden="true" />
      </button>
    </section>}
    <div className="cp-builder-tabs" role="tablist" aria-label={copy.component}>
      {['components', 'foundations'].map(tab => <button key={tab} id={`builder-tab-${tab}`} role="tab" type="button" aria-controls={`builder-panel-${tab}`} aria-selected={activeTab === tab} tabIndex={activeTab === tab ? 0 : -1} disabled={navigationPaused} onKeyDown={handleTabKey} onClick={() => changeTab(tab)}>{copy[tab]}</button>)}
    </div>
    {navigationPaused && <p className="cp-builder-operation-notice" role="status">{copy.paused}</p>}
    <div id="builder-panel-components" role="tabpanel" aria-labelledby="builder-tab-components" hidden={activeTab !== 'components'}>
      {catalogue?.components.length ? <div className="cp-builder-layout">
        <aside className="cp-builder-chooser" aria-label={copy.choose}>
          <div id="builder-component-filters" className={`cp-builder-filter-controls ${filtersOpen ? 'is-open' : ''}`}><label className="cp-builder-field-label" htmlFor="builder-domain">{copy.domain}</label><select id="builder-domain" className="cp-builder-select" value={selectedDomain} disabled={navigationPaused} onChange={event => setSelectedDomain(event.target.value)}><option value="">{copy.allDomains}</option>{domains.map(domain => <option key={domain} value={domain}>{domain}</option>)}</select>
            <label className="cp-builder-search"><Search aria-hidden="true" /><input aria-label={copy.search} placeholder={copy.search} type="search" value={query} disabled={navigationPaused} onChange={event => setQuery(event.target.value)} /></label></div>
          <div className="cp-builder-mobile-chooser"><label className="cp-builder-field-label" htmlFor="builder-component-mobile">{copy.component}</label><select id="builder-component-mobile" className="cp-builder-select" disabled={navigationPaused} value={mobileComponents.some(component => component.id === selectedId) ? selectedId : ''} onChange={event => selectComponent(catalogue.components.find(component => component.id === event.target.value))}><option value="" disabled>{copy.choose}</option>{mobileComponents.map(component => <option key={component.id} value={component.id}>{component.title}{isComponentDraftDirty(drafts[component.id]) ? ` — ${copy.draft}` : ''}</option>)}</select></div>
          <button type="button" className="cp-builder-text-button cp-builder-mobile-filters" disabled={navigationPaused} aria-expanded={filtersOpen} aria-controls="builder-component-filters" onClick={() => setFiltersOpen(current => !current)}><Search aria-hidden="true" />{copy.filters}</button>
          <ul className="cp-builder-component-list">{visibleComponents.map(component => <li key={component.id}><button type="button" disabled={navigationPaused} aria-current={component.id === selectedId ? 'true' : undefined} onClick={() => selectComponent(component)}><span><span className="cp-builder-component-name">{component.title}</span><span className="cp-builder-component-status">{componentStatus(component, drafts[component.id], copy)}</span></span><ChevronRight aria-hidden="true" /></button></li>)}</ul>
          {visibleComponents.length === 0 && <div className="cp-builder-no-matches"><p>{copy.noMatches}</p><button type="button" disabled={navigationPaused} className="cp-builder-text-button" onClick={() => { setQuery(''); setSelectedDomain('') }}>{copy.clearSearch}</button></div>}
        </aside>
        <section className="cp-builder-editor" aria-labelledby="builder-component-title">{selected && draft && <>
          <header className="cp-builder-component-header"><div><h2 id="builder-component-title">{selected.title}</h2><span className="cp-builder-state-label">{componentStatus(selected, draft, copy)}</span></div><p>{selected.outcome}</p></header>
          <ol className="cp-builder-progress" aria-label={copy.component}><li><span aria-hidden="true">{selected.state.applicability && selected.state.applicability !== 'unknown' ? <Check /> : '1'}</span>{copy.arrangements}</li><li className={!draft.result ? 'is-current' : ''} aria-current={!draft.result ? 'step' : undefined}><span aria-hidden="true">2</span>{copy.inputs}</li><li className={draft.result ? 'is-current' : ''} aria-current={draft.result ? 'step' : undefined}><span aria-hidden="true">3</span>{copy.review}</li></ol>
          <div className="cp-builder-coverage"><VentureComponentCoverage key={selected.id} component={selected} choices={catalogue.coverage_choices || []} open={managing} onOpenChange={changeManagement} disabled={connecting || building || reloading || refreshing} onSaved={coverageSaved} onDirtyChange={setManagementDirty} onBusyChange={setManagementBusy} /></div>
          <VentureComponentConnections key={`connections-${selected.id}`} component={selected} open={connecting} onOpenChange={changeConnections} disabled={managing || building || reloading || refreshing} onSaved={connectionsSaved} onDirtyChange={setConnectionsDirty} onBusyChange={setConnectionsBusy} onObservedVersion={connectionVersionObserved} />
          {seedEntries.length > 0 && (
            <details className="cp-builder-journey-bridge rounded-xl border border-border bg-card/70 px-4 py-3 mb-4" open>
              <summary className="flex flex-wrap items-center justify-between gap-2 cursor-pointer text-sm font-semibold text-foreground">
                <span>{locale === 'nl' ? 'Uit jouw voortgang (Fase 1–7)' : 'From Your Journey (Phases 1–7)'}</span>
                <span className="inline-flex items-center gap-2 text-xs font-semibold text-primary">
                  {journeySeed.source_phase}
                </span>
              </summary>
              <dl className="mt-3 grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs">
                {seedEntries.map(([label, val]) => (
                  <div key={label} className="rounded-lg border border-border/70 bg-muted/40 px-3 py-2">
                    <dt className="font-semibold text-foreground">{label}</dt>
                    <dd className="mt-0.5 text-muted-foreground break-words">{String(val)}</dd>
                  </div>
                ))}
              </dl>
              <div className="mt-3 flex justify-end">
                <Link to={sourcePhaseRoute} className="inline-flex items-center gap-1 text-xs font-semibold text-primary hover:underline">
                  <span>{locale === 'nl' ? `Bekijk bron in ${journeySeed.source_phase}` : `Review source in ${journeySeed.source_phase}`}</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </div>
            </details>
          )}
          {(() => {
            const linkedSubnodes = findBlueprintSubnodes(ventureTree, selected.id)
            if (linkedSubnodes.length === 0) return null
            return (
              <div className="rounded-xl border border-border bg-card/70 px-4 py-3 mb-4" data-testid="builder-blueprint-strip">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-foreground">
                      {locale === 'nl' ? 'Gekoppelde Blauwdruk-nodes:' : 'Linked Blueprint Nodes:'}
                    </span>
                    {linkedSubnodes.slice(0, 3).map(sub => (
                      <span key={sub.id} className="px-2 py-0.5 rounded-full border border-border bg-muted text-foreground font-mono">
                        {sub.id} · {locale === 'nl' ? sub.title_nl : sub.title_en} ({sub.certainty})
                      </span>
                    ))}
                  </div>
                  <Link to="/venture-blueprint" className="inline-flex items-center gap-1 font-semibold text-primary hover:underline">
                    <span>{locale === 'nl' ? 'Bekijk playbook' : 'View playbook'}</span>
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Link>
                </div>
              </div>
            )
          })()}
          <form onSubmit={buildComponent} data-testid="analysis-form" className="cp-builder-form" aria-busy={building || reloading}>
            <h3>{copy.question}</h3><p className="cp-builder-form-hint">{copy.hint}</p>
            <VentureAnalysisInputs key={selected.id} inputs={selected.inputs} values={draft.values} disabled={managing || connecting || reloading || refreshing} components={catalogue.components} onChange={editInput} />
            {draft.error && <p role="alert" className="cp-builder-error">{draft.error}</p>}{draft.stale && <p className="cp-builder-stale">{copy.notices.facts_changed}</p>}
            <div className="cp-builder-submit-row"><button type="submit" disabled={navigationPaused || draft.stale || !editorReady} className="cp-builder-button">{building && <Loader2 className="cp-builder-spinner" aria-hidden="true" />}{building ? copy.building : copy.build}<ArrowRight aria-hidden="true" /></button><span className={dirty ? 'cp-builder-save-state is-dirty' : 'cp-builder-save-state'}>{dirty ? copy.unsaved : draft.result ? copy.savedStatus : copy.unchanged}</span></div>
            <button type="button" disabled={navigationPaused} onClick={reloadAnalysis} className="cp-builder-text-button cp-builder-reload">{reloading ? copy.reloading : copy.reload}</button><p role="status" className="cp-builder-notice">{draft.notice && draft.notice !== 'facts_changed' ? copy.notices[draft.notice] : ''}</p>
          </form>
          <div className="cp-builder-result-region"><ResultPanel result={draft.result} pending={building} copy={copy} componentId={selected.id} locale={locale} discoveryKind={discoveryInput?.register_type || null} analysisReview={draft.analysisReview} /></div>
          <VentureComponentHistory key={selected.id} component={selected} />
        </>}</section>
      </div> : <section className="cp-builder-empty"><FileText aria-hidden="true" /><h2>{copy.empty}</h2><p>{copy.emptyDetail}</p></section>}
    </div>
    <div id="builder-panel-foundations" role="tabpanel" aria-labelledby="builder-tab-foundations" hidden={activeTab !== 'foundations'} className="cp-builder-foundations">{foundationVisited && <LoadedModule resource={foundationsModule} testId="foundations-module">{({ default: VentureFoundations }) => <VentureFoundations refreshKey={foundationRevision} onDirtyChange={setFoundationDirty} onBusyChange={setFoundationBusy} />}</LoadedModule>}</div>
  </div>
}

export default function VentureBuilderPage() {
  const { user } = useAuth()
  // Remount on owner change: no previous-owner drafts or async continuations.
  // These drafts are page-local and never written to browser storage.
  return <BuilderWorkspace key={user?.id ?? 'signed-out'} />
}
