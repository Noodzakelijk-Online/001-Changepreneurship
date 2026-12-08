import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Calculator,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Compass,
  Filter,
  GitBranch,
  Globe,
  Layers,
  ListChecks,
  Loader2,
  Lock,
  Network,
  RefreshCw,
  Search,
  ShieldAlert,
  Sparkles,
  X,
} from 'lucide-react';
import { useI18n } from '../../contexts/I18nContext.jsx';
import apiService from '../../services/api.js';
import {
  extractActiveCrossAxisRisks,
  filterBookChapters,
  filterKnowledgeGraphFacts,
  filterOnlineSteps,
  filterTreeNodes,
  findCurrentOnlineStep,
  getStatusMeta,
  SAFETY_TIER_STATUS_META,
  sortFailureWarnings,
  toggleStepCheckMap,
} from './ventureTreeState.js';
import './VentureTreeExplorer.css';

export default function VentureTreeExplorer() {
  const { locale } = useI18n();
  const isNl = locale === 'nl';

  const [tree, setTree] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [savingContext, setSavingContext] = useState(false);
  const [contextNotice, setContextNotice] = useState('');

  // Configurator draft state
  const [entryRoute, setEntryRoute] = useState('full_time_startup');
  const [businessTypes, setBusinessTypes] = useState([]);
  const [onlineArchetype, setOnlineArchetype] = useState('');

  // View switcher & Online 10-Step Launch Blueprint state
  const [viewMode, setViewMode] = useState('steps');
  const [selectedStepId, setSelectedStepId] = useState(null);
  const [savingCheckId, setSavingCheckId] = useState('');
  const [showSiteQaFeatures, setShowSiteQaFeatures] = useState(false);
  const [showSiteGoalModels, setShowSiteGoalModels] = useState(false);
  const [partFilter, setPartFilter] = useState('all');

  // Chapter Encyclopedia drawer state
  const [selectedChapterId, setSelectedChapterId] = useState(null);
  const [chapterDetail, setChapterDetail] = useState(null);
  const [chapterLoading, setChapterLoading] = useState(false);

  // Knowledge Graph Explorer state (CKPG v3.0)
  const [knowledgeGraph, setKnowledgeGraph] = useState(null);
  const [graphDomainFilter, setGraphDomainFilter] = useState('all');
  const [graphStaleOnly, setGraphStaleOnly] = useState(false);
  const [selectedFactId, setSelectedFactId] = useState(null);
  const [acknowledgingNodeId, setAcknowledgingNodeId] = useState('');

  // Filters & expansion
  const [axisFilter, setAxisFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');
  const [showInapplicable, setShowInapplicable] = useState(true);
  const [query, setQuery] = useState('');
  const [expandedNodes, setExpandedNodes] = useState({ F1: true, B0: true, B1: true });

  // Playbook drawer state
  const [selectedPlaybookId, setSelectedPlaybookId] = useState(null);
  const [playbookData, setPlaybookData] = useState(null);
  const [playbookLoading, setPlaybookLoading] = useState(false);
  const [pulseStatus, setPulseStatus] = useState('in_progress');
  const [pulseNote, setPulseNote] = useState('');
  const [pulseError, setPulseError] = useState('');
  const [savingPulse, setSavingPulse] = useState(false);

  const loadTree = useCallback(async () => {
    setLoading(true);
    setError('');
    const [res, kgRes] = await Promise.all([
      apiService.getVentureTree(),
      apiService.getKnowledgeGraphContext().catch(() => null),
    ]);
    if (res?.success && res.data) {
      setTree(res.data);
      setEntryRoute(res.data.profile_context?.entry_route || 'full_time_startup');
      setBusinessTypes(res.data.profile_context?.business_types || []);
      setOnlineArchetype(res.data.profile_context?.online_archetype || '');
      const obpSteps = res.data.online_launch_blueprint?.steps || [];
      setSelectedStepId(prev => prev || res.data.online_launch_blueprint?.current_step_id || obpSteps[0]?.id || 'OB-01');
    } else {
      setError(res?.error || (isNl ? 'Kon de Venture Blauwdruk niet laden.' : 'Could not load Venture Blueprint.'));
    }
    if (kgRes?.success && kgRes.data) {
      setKnowledgeGraph(kgRes.data);
      const firstFact = kgRes.data.facts?.find(f => f.populated) || kgRes.data.facts?.[0];
      if (firstFact) {
        setSelectedFactId(prev => prev || firstFact.id);
      }
    }
    setLoading(false);
  }, [isNl]);

  useEffect(() => {
    loadTree();
  }, [loadTree]);

  const openPlaybook = useCallback(
    async nodeId => {
      setSelectedPlaybookId(nodeId);
      setPlaybookLoading(true);
      setPulseError('');
      const existingPulse = tree?.profile_context?.node_pulses?.[nodeId];
      setPulseStatus(existingPulse?.status || 'in_progress');
      setPulseNote(existingPulse?.note || '');
      const res = await apiService.getVenturePlaybook(nodeId);
      if (res?.success && res.data) {
        setPlaybookData(res.data);
      } else {
        setPlaybookData(null);
      }
      setPlaybookLoading(false);
    },
    [tree]
  );

  const openChapter = useCallback(async chapterId => {
    setSelectedPlaybookId(null);
    setSelectedChapterId(chapterId);
    setChapterLoading(true);
    const res = await apiService.getOnlineBlueprintChapter(chapterId);
    if (res?.success && res.data) {
      setChapterDetail(res.data);
    } else {
      setChapterDetail(null);
    }
    setChapterLoading(false);
  }, []);

  const handleToggleBusinessType = typeId => {
    setBusinessTypes(prev =>
      prev.includes(typeId) ? prev.filter(id => id !== typeId) : [...prev, typeId]
    );
  };

  const handleSaveContext = async () => {
    setSavingContext(true);
    setContextNotice('');
    setError('');
    const res = await apiService.updateVentureTreeContext({
      entry_route: entryRoute,
      business_types: businessTypes,
      online_archetype: onlineArchetype || null,
    });
    setSavingContext(false);
    if (res?.success && res.data) {
      setTree(res.data);
      setContextNotice(isNl ? 'Startroute, bedrijfstype en online model opgeslagen en herberekend.' : 'Entry route, business types, and online model saved and recalculated.');
    } else {
      setError(res?.error || (isNl ? 'Opslaan mislukt.' : 'Save failed.'));
    }
  };

  const handleToggleStepCheck = async checkId => {
    if (!checkId || savingCheckId) return;
    setSavingCheckId(checkId);
    setError('');
    setContextNotice('');
    const currentChecks = tree?.profile_context?.step_checks || {};
    const nextPatch = toggleStepCheckMap(currentChecks, checkId);
    const res = await apiService.updateVentureTreeContext({
      step_checks: nextPatch,
    });
    setSavingCheckId('');
    if (res?.success && res.data) {
      setTree(res.data);
      setContextNotice(
        isNl
          ? 'Stap-afvinking opgeslagen en live bijgewerkt.'
          : 'Blueprint step item saved and recalculated.'
      );
    } else {
      setError(res?.error || (isNl ? 'Kon vinkje niet opslaan.' : 'Could not save checklist item.'));
    }
  };

  const handleChangeArchetype = async nextArchetype => {
    setOnlineArchetype(nextArchetype);
    setSavingContext(true);
    setError('');
    const res = await apiService.updateVentureTreeContext({
      online_archetype: nextArchetype || null,
    });
    setSavingContext(false);
    if (res?.success && res.data) {
      setTree(res.data);
      setContextNotice(
        isNl ? 'Online archetype bijgewerkt.' : 'Online business archetype updated.'
      );
    } else {
      setError(res?.error || (isNl ? 'Opslaan mislukt.' : 'Save failed.'));
    }
  };

  const handleSavePulse = async e => {
    e.preventDefault();
    if (!selectedPlaybookId) return;
    setSavingPulse(true);
    setPulseError('');
    const res = await apiService.updateVentureTreeContext({
      node_pulses: {
        [selectedPlaybookId]: {
          status: pulseStatus,
          note: pulseNote,
        },
      },
    });
    setSavingPulse(false);
    if (res?.success && res.data) {
      setTree(res.data);
      setContextNotice(
        isNl
          ? `Operationele status voor ${selectedPlaybookId} opgeslagen.`
          : `Operational pulse for ${selectedPlaybookId} saved.`
      );
    } else {
      setPulseError(res?.error || (isNl ? 'Status opslaan mislukt.' : 'Could not save node pulse.'));
    }
  };

  const filteredFounderNodes = useMemo(
    () =>
      axisFilter === 'business'
        ? []
        : filterTreeNodes(tree?.tracks?.founder?.nodes || [], {
            query,
            statusFilter,
            showInapplicable,
          }),
    [tree, axisFilter, query, statusFilter, showInapplicable]
  );

  const filteredBusinessNodes = useMemo(
    () =>
      axisFilter === 'founder'
        ? []
        : filterTreeNodes(tree?.tracks?.business?.nodes || [], {
            query,
            statusFilter,
            showInapplicable,
          }),
    [tree, axisFilter, query, statusFilter, showInapplicable]
  );

  const sortedWarnings = useMemo(
    () => sortFailureWarnings(tree?.active_failure_warnings || []),
    [tree]
  );

  const activeCrossRisks = useMemo(
    () => extractActiveCrossAxisRisks(tree?.cross_axis_impacts || []),
    [tree]
  );

  const onlineBlueprint = tree?.online_launch_blueprint || {};
  const onlineSteps = useMemo(() => onlineBlueprint.steps || [], [onlineBlueprint.steps]);
  const filteredOnlineSteps = useMemo(
    () => filterOnlineSteps(onlineSteps, { query, statusFilter }),
    [onlineSteps, query, statusFilter]
  );
  const activeOnlineStep = useMemo(() => {
    if (!onlineSteps.length) return null;
    return (
      onlineSteps.find(s => s.id === selectedStepId) ||
      findCurrentOnlineStep(onlineSteps) ||
      onlineSteps[0]
    );
  }, [onlineSteps, selectedStepId]);
  const activeStepIndex = useMemo(
    () => (activeOnlineStep ? onlineSteps.findIndex(s => s.id === activeOnlineStep.id) : -1),
    [onlineSteps, activeOnlineStep]
  );
  const bookParts = useMemo(() => onlineBlueprint.book_parts || [], [onlineBlueprint.book_parts]);
  const chaptersIndex = useMemo(() => onlineBlueprint.chapters_index || [], [onlineBlueprint.chapters_index]);
  const filteredChapters = useMemo(
    () => filterBookChapters(chaptersIndex, { query, partFilter }),
    [chaptersIndex, query, partFilter]
  );
  const encyclopediaStats = onlineBlueprint.encyclopedia_stats || {};

  const graphFacts = useMemo(() => knowledgeGraph?.facts || [], [knowledgeGraph]);
  const filteredGraphFacts = useMemo(
    () => filterKnowledgeGraphFacts(graphFacts, { query, domainFilter: graphDomainFilter, staleOnly: graphStaleOnly }),
    [graphFacts, query, graphDomainFilter, graphStaleOnly]
  );
  const activeFact = useMemo(
    () =>
      filteredGraphFacts.find(f => f.id === selectedFactId) ||
      filteredGraphFacts[0] ||
      graphFacts.find(f => f.id === selectedFactId) ||
      null,
    [filteredGraphFacts, graphFacts, selectedFactId]
  );
  const handleAcknowledgeStaleNode = async nodeId => {
    setAcknowledgingNodeId(nodeId);
    const res = await apiService.acknowledgeStaleNode(nodeId);
    setAcknowledgingNodeId('');
    if (res?.success) {
      setContextNotice(
        isNl
          ? `Verouderd-signaal voor ${nodeId} gemarkeerd als herzien.`
          : `Marked stale alert for ${nodeId} as reviewed.`
      );
      await loadTree();
    }
  };

  if (loading && !tree) {
    return (
      <div className="cp-vtree flex items-center justify-center min-h-[50vh]" role="status">
        <Loader2 className="h-6 w-6 animate-spin text-primary mr-2" aria-hidden="true" />
        <span>{isNl ? 'Master Blueprint laden...' : 'Loading Master Blueprint...'}</span>
      </div>
    );
  }

  const summary = tree?.summary || {};
  const kbStats = tree?.knowledge_stats || {};

  const renderTrackColumn = (trackMeta, nodes) => (
    <section aria-label={isNl ? trackMeta?.title_nl : trackMeta?.title_en}>
      <div className="cp-vtree-track-header">
        <div>
          <h2 className="text-lg font-bold flex items-center gap-2">
            <Layers className="h-4 w-4 text-primary" aria-hidden="true" />
            <span>{isNl ? trackMeta?.title_nl : trackMeta?.title_en}</span>
          </h2>
          <p className="text-xs text-muted-foreground mt-0.5">
            {isNl ? `${trackMeta?.completion_pct || 0}% afgerond` : `${trackMeta?.completion_pct || 0}% completed`}
          </p>
        </div>
        <span className="cp-vtree-badge tone-progress">{trackMeta?.completion_pct || 0}%</span>
      </div>

      <div className="cp-vtree-node-list">
        {nodes.length === 0 ? (
          <div className="cp-vtree-card text-sm text-muted-foreground">
            {isNl ? 'Geen onderdelen gevonden voor dit filter.' : 'No nodes match the current filter.'}
          </div>
        ) : (
          nodes.map(node => {
            const isExpanded = Boolean(expandedNodes[node.id] || query.trim());
            const statusMeta = getStatusMeta(node.status);
            return (
              <article key={node.id} className="cp-vtree-node" data-testid={`tree-node-${node.id}`}>
                <button
                  type="button"
                  className="cp-vtree-node-toggle"
                  aria-expanded={isExpanded}
                  onClick={() =>
                    setExpandedNodes(prev => ({ ...prev, [node.id]: !prev[node.id] }))
                  }
                >
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-bold text-primary">{node.id}</span>
                      <span className="font-semibold text-sm">
                        {isNl ? node.title_nl : node.title_en}
                      </span>
                      <span className={`cp-vtree-badge tone-${statusMeta.tone}`}>
                        {isNl ? statusMeta.nl : statusMeta.en}
                      </span>
                      <span className="text-[11px] font-mono text-muted-foreground">
                        {node.certainty} · {node.completion_pct}%
                      </span>
                    </div>
                    <p className="text-xs text-muted-foreground mt-1">
                      {isNl ? node.summary_nl : node.summary_en}
                    </p>
                  </div>
                  {isExpanded ? (
                    <ChevronDown className="h-4 w-4 shrink-0 text-muted-foreground" />
                  ) : (
                    <ChevronRight className="h-4 w-4 shrink-0 text-muted-foreground" />
                  )}
                </button>

                {isExpanded && (
                  <div className="cp-vtree-subnodes">
                    <div className="flex flex-wrap justify-between items-center gap-2 pb-1">
                      <span className="text-[11px] font-medium text-muted-foreground">
                        {(node.subnodes || []).length} {isNl ? 'sub-onderdelen' : 'sub-nodes'}
                      </span>
                      <button
                        type="button"
                        className="cp-vtree-btn is-secondary !min-h-[32px] !py-1 !px-2.5 text-xs"
                        onClick={() => openPlaybook(node.id)}
                      >
                        <BookOpen className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>{isNl ? 'Open Playbook' : 'Open Playbook'}</span>
                      </button>
                    </div>

                    {(node.subnodes || []).map(sub => {
                      const subMeta = getStatusMeta(sub.status);
                      return (
                        <div
                          key={sub.id}
                          data-testid={`tree-subnode-${sub.id}`}
                          className={`cp-vtree-sub ${!sub.applicable ? 'is-inapplicable' : ''}`}
                        >
                          <div className="flex flex-wrap items-start justify-between gap-2">
                            <div className="min-w-0">
                              <div className="flex flex-wrap items-center gap-1.5">
                                <span className="font-mono text-xs font-semibold text-primary">
                                  {sub.id}
                                </span>
                                <h3 className="text-sm font-semibold">
                                  {isNl ? sub.title_nl : sub.title_en}
                                </h3>
                                <span className={`cp-vtree-badge tone-${subMeta.tone}`}>
                                  {isNl ? subMeta.nl : subMeta.en}
                                </span>
                                <span className="text-[11px] font-mono text-muted-foreground">
                                  {sub.certainty} · {sub.safety_tier}
                                </span>
                              </div>
                              {!sub.applicable && sub.inapplicability_reason && (
                                <p className="text-xs text-muted-foreground mt-1">
                                  {sub.inapplicability_reason}
                                </p>
                              )}
                            </div>

                            <div className="flex flex-wrap items-center gap-1.5">
                              <button
                                type="button"
                                className="cp-vtree-btn is-secondary !min-h-[30px] !py-1 !px-2.5 text-xs"
                                onClick={() => openPlaybook(sub.id)}
                                data-testid={`open-playbook-${sub.id}`}
                              >
                                <BookOpen className="h-3.5 w-3.5" aria-hidden="true" />
                                <span>Playbook</span>
                              </button>
                              {sub.primary_route && sub.primary_route !== '/venture-blueprint' && (
                                <Link
                                  to={sub.primary_route}
                                  className="cp-vtree-btn is-secondary !min-h-[30px] !py-1 !px-2.5 text-xs no-underline"
                                >
                                  {isNl ? 'Open stap' : 'Go to step'}
                                </Link>
                              )}
                            </div>
                          </div>

                          {(sub.determinants_nl?.length > 0 || sub.determinants_en?.length > 0) && (
                            <ul className="mt-2 space-y-1 text-xs text-muted-foreground list-disc pl-4">
                              {(isNl ? sub.determinants_nl : sub.determinants_en).map(item => (
                                <li key={item}>{item}</li>
                              ))}
                            </ul>
                          )}

                          {sub.signals_observed?.length > 0 && (
                            <div className="mt-2 flex flex-wrap gap-1.5">
                              {sub.signals_observed.map(sig => (
                                <span
                                  key={sig}
                                  className="text-[11px] rounded-md px-2 py-0.5 bg-muted border border-border text-foreground"
                                >
                                  {sig}
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}
              </article>
            );
          })
        )}
      </div>
    </section>
  );

  return (
    <div className="cp-vtree" data-testid="venture-tree-explorer">
      <header className="cp-vtree-header">
        <div>
          <div className="flex flex-wrap items-center gap-2 mb-1">
            <span className="cp-vtree-badge tone-progress">
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              {isNl ? 'Dual-Axis Kennisboom v2.0' : 'Dual-Axis Knowledge Tree v2.0'}
            </span>
            <span className="text-xs font-mono text-muted-foreground">
              {kbStats.playbooks_count || 0} playbooks · {kbStats.failure_rules_count || 0} {isNl ? 'risicoregels' : 'failure rules'}
            </span>
          </div>
          <h1>
            {isNl
              ? 'Ondernemer & Bedrijfsopbouw Blauwdruk'
              : 'Founder & Business Construction Blueprint'}
          </h1>
          <p>
            {isNl
              ? 'Stapsgewijze Online Business Blauwdruk (10 stappen · 19 hoofdstukken) en volledige Dual-Axis kennisboom (F1–F8 & B0–B10) met EFMD (36 ch.) en Entrepreneur.com.'
              : 'Step-by-step Online Business Launch Blueprint (10 steps · 19 chapters) integrated with the full Dual-Axis Master Tree (F1–F8 & B0–B10), EFMD (36 ch.), and Entrepreneur.com.'}
          </p>
        </div>

        <div className="flex flex-wrap gap-3 text-right">
          <div className="cp-vtree-card !py-2.5 !px-4" data-testid="kpi-online-steps">
            <div className="text-[11px] text-muted-foreground uppercase font-semibold">
              {isNl ? 'Online Lanceerstappen' : 'Online Launch Steps'}
            </div>
            <div className="text-lg font-bold">
              {onlineBlueprint.completed_steps_count || 0}/{onlineBlueprint.total_steps_count || 10}
              <span className="text-xs font-mono text-muted-foreground ml-1.5">
                ({onlineBlueprint.completed_checks_count || 0}/{onlineBlueprint.total_checks_count || 0})
              </span>
            </div>
          </div>
          <div className="cp-vtree-card !py-2.5 !px-4">
            <div className="text-[11px] text-muted-foreground uppercase font-semibold">
              {isNl ? 'Gevalideerd' : 'Validated'}
            </div>
            <div className="text-lg font-bold">
              {summary.validated_subnodes || 0}/{summary.applicable_subnodes || 0}
            </div>
          </div>
          <div className="cp-vtree-card !py-2.5 !px-4">
            <div className="text-[11px] text-muted-foreground uppercase font-semibold">
              {isNl ? 'Direct bewijs' : 'Direct evidence'}
            </div>
            <div className="text-lg font-bold">{summary.validating_evidence_count || 0}</div>
          </div>
        </div>
      </header>

      {error && (
        <div className="cp-vtree-card mb-4 border-rose-500/40 text-rose-600 dark:text-rose-300 text-sm" role="alert">
          {error}
        </div>
      )}

      {contextNotice && (
        <div className="cp-vtree-card mb-4 border-emerald-500/40 text-emerald-700 dark:text-emerald-300 text-sm" role="status">
          {contextNotice}
        </div>
      )}

      {/* 3-Tier Safety Ladder */}
      <section className="cp-vtree-ladder" aria-label={isNl ? 'Veiligheidsladder N1–N3' : 'Safety Ladder N1–N3'}>
        {(tree?.safety_ladder?.tiers || []).map(tier => {
          const isCurrent = tree?.safety_ladder?.current_tier === tier.id;
          const tMeta = SAFETY_TIER_STATUS_META[tier.status] || SAFETY_TIER_STATUS_META.attention;
          return (
            <div
              key={tier.id}
              data-testid={`safety-tier-${tier.id}`}
              className={`cp-vtree-tier ${isCurrent ? 'is-current' : ''}`}
            >
              <div className="cp-vtree-tier-head">
                <span className="font-mono text-xs font-bold text-primary">{tier.id}</span>
                <span className={`cp-vtree-badge tone-${tMeta.tone}`}>
                  {tier.status === 'locked' && <Lock className="h-3 w-3" aria-hidden="true" />}
                  {tier.status === 'ready' && <CheckCircle2 className="h-3 w-3" aria-hidden="true" />}
                  {isNl ? tMeta.nl : tMeta.en}
                </span>
              </div>
              <div className="text-sm font-semibold">{isNl ? tier.nl : tier.en}</div>
              {tier.blocking_reasons?.length > 0 && (
                <ul className="text-xs text-rose-600 dark:text-rose-300 list-disc pl-4 space-y-0.5">
                  {tier.blocking_reasons.map(r => (
                    <li key={r}>{r}</li>
                  ))}
                </ul>
              )}
              {tier.gap_checks?.length > 0 && (
                <p className="text-xs text-muted-foreground">
                  {tier.gap_checks.slice(0, 2).join(' · ')}
                </p>
              )}
            </div>
          );
        })}
      </section>

      {/* Interactive Entry Route + Business Type Configurator */}
      <section className="cp-vtree-card cp-vtree-config-grid" aria-label={isNl ? 'Startroute en bedrijfstype' : 'Entry route and business type'}>
        <div>
          <label htmlFor="vtree-entry-route" className="text-sm font-semibold flex items-center gap-1.5">
            <Compass className="h-4 w-4 text-primary" aria-hidden="true" />
            <span>{isNl ? 'Startroute (hoe start je?)' : 'Entry Route (how are you entering?)'}</span>
          </label>
          <select
            id="vtree-entry-route"
            className="cp-vtree-select w-full mt-2"
            value={entryRoute}
            onChange={e => setEntryRoute(e.target.value)}
          >
            {(tree?.entry_route_catalog || []).map(route => (
              <option key={route.id} value={route.id}>
                {isNl ? route.nl : route.en}
              </option>
            ))}
          </select>
          <p className="text-xs text-muted-foreground mt-2">
            {isNl
              ? 'Bepaalt direct of Overname Due Diligence (15-punts) of Franchise FDD (23 items) actief wordt.'
              : 'Dynamically toggles Acquisition 15-pt Due Diligence or Franchise 23-item FDD workflows.'}
          </p>
        </div>

        <div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-sm font-semibold">
              {isNl ? 'Bedrijfstype(n)' : 'Business Archetype(s)'}
            </span>
            <button
              type="button"
              className="cp-vtree-btn"
              onClick={handleSaveContext}
              disabled={savingContext}
              data-testid="save-tree-context-btn"
            >
              {savingContext && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
              <span>{isNl ? 'Route & type toepassen' : 'Apply route & types'}</span>
            </button>
          </div>
          <div className="cp-vtree-chip-group">
            {(tree?.business_type_catalog || []).map(bt => {
              const selected = businessTypes.includes(bt.id);
              return (
                <button
                  key={bt.id}
                  type="button"
                  data-testid={`bt-chip-${bt.id}`}
                  aria-pressed={selected}
                  className={`cp-vtree-chip ${selected ? 'is-selected' : ''}`}
                  onClick={() => handleToggleBusinessType(bt.id)}
                >
                  {isNl ? bt.nl : bt.en}
                </button>
              );
            })}
          </div>
        </div>
      </section>

      {/* Active Failure-Prevention Warnings */}
      {sortedWarnings.length > 0 && (
        <section aria-label={isNl ? 'Actieve faalrisico-signalen' : 'Active failure prevention rules'}>
          <h2 className="text-sm font-bold uppercase tracking-wider text-muted-foreground mb-2 flex items-center gap-1.5">
            <ShieldAlert className="h-4 w-4 text-amber-500" aria-hidden="true" />
            <span>
              {isNl
                ? `Actieve Faalpreventie-Regels (${sortedWarnings.length})`
                : `Active Failure-Prevention Guardrails (${sortedWarnings.length})`}
            </span>
          </h2>
          <div className="cp-vtree-warnings">
            {sortedWarnings.map(warn => (
              <div
                key={warn.id}
                data-testid={`warning-${warn.id}`}
                className="cp-vtree-card !p-3.5 flex flex-col justify-between gap-2"
              >
                <div>
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="font-mono text-xs font-bold text-primary">{warn.node_id}</span>
                    <span
                      className={`cp-vtree-badge ${
                        warn.severity === 'critical' || warn.severity === 'high'
                          ? 'tone-critical'
                          : 'tone-warning'
                      }`}
                    >
                      {warn.severity}
                    </span>
                  </div>
                  <h3 className="text-sm font-semibold">{isNl ? warn.title_nl : warn.title_en}</h3>
                  <p className="text-xs text-muted-foreground mt-1">
                    {isNl ? warn.advice_nl : warn.advice_en}
                  </p>
                </div>
                <button
                  type="button"
                  className="cp-vtree-btn is-secondary !min-h-[32px] !py-1 text-xs self-start"
                  onClick={() => openPlaybook(warn.node_id)}
                >
                  <BookOpen className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>{isNl ? `Bekijk aanpak (${warn.node_id})` : `View Playbook (${warn.node_id})`}</span>
                </button>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Cross-Axis Founder -> Business Impacts */}
      {activeCrossRisks.length > 0 && (
        <section className="cp-vtree-card mb-5 border-amber-500/40" aria-label="Cross-axis constraints">
          <h2 className="text-sm font-bold flex items-center gap-2 mb-2">
            <GitBranch className="h-4 w-4 text-amber-500" aria-hidden="true" />
            <span>
              {isNl
                ? 'Actieve Koppeling Track A → Track B'
                : 'Active Cross-Axis Constraints (Track A → Track B)'}
            </span>
          </h2>
          <ul className="space-y-1.5 text-xs">
            {activeCrossRisks.map(edge => (
              <li key={`${edge.source}-${edge.target}`} className="flex flex-wrap items-center gap-2">
                <span className="font-mono font-bold text-primary">
                  {edge.source} → {edge.target}
                </span>
                <span className="text-muted-foreground">{isNl ? edge.rule_nl : edge.rule_en}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* Tree Search & Filters */}
      <div className="cp-vtree-controls">
        <label className="cp-vtree-search">
          <Search className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
          <input
            type="search"
            value={query}
            onChange={e => setQuery(e.target.value)}
            placeholder={
              isNl
                ? 'Zoek op stap, node, SEO, accrual, hosting, FDD, KPI...'
                : 'Search step, node, SEO, accrual, hosting, FDD, KPI...'
            }
            aria-label={isNl ? 'Zoek in de bedrijfsblauwdruk' : 'Search venture blueprint'}
          />
        </label>

        <div className="flex items-center gap-2">
          <Filter className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
          {viewMode === 'tree' && (
            <select
              aria-label={isNl ? 'Filter op as' : 'Filter by axis'}
              className="cp-vtree-select"
              value={axisFilter}
              onChange={e => setAxisFilter(e.target.value)}
            >
              <option value="all">{isNl ? 'Beide tracks (A + B)' : 'Both tracks (A + B)'}</option>
              <option value="founder">{isNl ? 'Alleen Ondernemer (Track A)' : 'Founder only (Track A)'}</option>
              <option value="business">{isNl ? 'Alleen Bedrijf (Track B)' : 'Business only (Track B)'}</option>
            </select>
          )}

          <select
            aria-label={isNl ? 'Filter op status' : 'Filter by status'}
            className="cp-vtree-select"
            value={statusFilter}
            onChange={e => setStatusFilter(e.target.value)}
          >
            <option value="all">{isNl ? 'Alle statussen' : 'All statuses'}</option>
            <option value="blocked">{isNl ? 'Geblokkeerd' : 'Blocked'}</option>
            <option value="gap">{isNl ? 'Aandachtspunt' : 'Gap'}</option>
            <option value="in_progress">{isNl ? 'In uitvoering' : 'In progress'}</option>
            <option value="unassessed">{isNl ? 'Niet getoetst' : 'Unassessed'}</option>
            <option value="validated">{isNl ? 'Gevalideerd' : 'Validated'}</option>
          </select>

          {viewMode === 'tree' && (
            <button
              type="button"
              className="cp-vtree-btn is-secondary"
              onClick={() => setShowInapplicable(v => !v)}
            >
              {showInapplicable
                ? isNl
                  ? 'Verberg n.v.t.'
                  : 'Hide N/A'
                : isNl
                ? 'Toon n.v.t.'
                : 'Show N/A'}
            </button>
          )}
        </div>
      </div>

      {/* Primary View Switcher */}
      <div className="cp-vtree-tabs" role="tablist" aria-label={isNl ? 'Blauwdruk weergave' : 'Blueprint view'}>
        <button
          type="button"
          role="tab"
          aria-selected={viewMode === 'steps'}
          data-testid="view-tab-steps"
          className={`cp-vtree-tab ${viewMode === 'steps' ? 'is-active' : ''}`}
          onClick={() => setViewMode('steps')}
        >
          <ListChecks className="h-4 w-4 text-primary" aria-hidden="true" />
          <span>{isNl ? '10-Stappen Online Blauwdruk (Ch. 1–19)' : '10-Step Launch Blueprint (Ch. 1–19)'}</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={viewMode === 'chapters'}
          data-testid="view-tab-chapters"
          className={`cp-vtree-tab ${viewMode === 'chapters' ? 'is-active' : ''}`}
          onClick={() => setViewMode('chapters')}
        >
          <BookOpen className="h-4 w-4 text-primary" aria-hidden="true" />
          <span>
            {isNl
              ? `19 Hoofdstukken Encyclopedie (${encyclopediaStats.total_matrices || 0} matrices)`
              : `19-Chapter Book Encyclopedia (${encyclopediaStats.total_matrices || 0} matrices)`}
          </span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={viewMode === 'graph'}
          data-testid="view-tab-graph"
          className={`cp-vtree-tab ${viewMode === 'graph' ? 'is-active' : ''}`}
          onClick={() => setViewMode('graph')}
        >
          <Network className="h-4 w-4 text-primary" aria-hidden="true" />
          <span>
            {isNl
              ? `Kennisgraaf (${knowledgeGraph?.summary?.populated_facts || 0}/${knowledgeGraph?.summary?.total_facts || 0})`
              : `Knowledge Graph (${knowledgeGraph?.summary?.populated_facts || 0}/${knowledgeGraph?.summary?.total_facts || 0})`}
          </span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={viewMode === 'tree'}
          data-testid="view-tab-tree"
          className={`cp-vtree-tab ${viewMode === 'tree' ? 'is-active' : ''}`}
          onClick={() => setViewMode('tree')}
        >
          <Layers className="h-4 w-4 text-primary" aria-hidden="true" />
          <span>{isNl ? 'Dual-Axis Kennisboom (Track A & B)' : 'Dual-Axis Master Tree (Track A & B)'}</span>
        </button>
      </div>

      {viewMode === 'steps' ? (
        <section className="space-y-5" data-testid="online-blueprint-view" aria-label={isNl ? '10-Stappen Online Blauwdruk' : '10-Step Online Launch Blueprint'}>
          {/* Online Business Archetype Selector & Progress Bar */}
          <div className="cp-vtree-card space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="min-w-[240px] flex-1">
                <label htmlFor="online-archetype-select" className="text-xs font-bold uppercase tracking-wider text-muted-foreground flex items-center gap-1.5">
                  <Globe className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
                  <span>{isNl ? 'Online Business Archetype (12 Modellen · Ch. 2 & 19)' : 'Online Business Archetype (12 Plays · Ch. 2 & 19)'}</span>
                </label>
                <select
                  id="online-archetype-select"
                  data-testid="online-archetype-select"
                  className="cp-vtree-select w-full mt-1.5"
                  value={onlineArchetype}
                  onChange={e => handleChangeArchetype(e.target.value)}
                >
                  <option value="">{isNl ? 'Selecteer primair online verdienmodel (optioneel)...' : 'Select primary online model (optional)...'}</option>
                  {(onlineBlueprint.archetypes_catalog || []).map(arch => (
                    <option key={arch.id} value={arch.id}>
                      {isNl ? arch.title_nl : arch.title_en}
                    </option>
                  ))}
                </select>
              </div>
              <div className="text-right">
                <div className="text-xs text-muted-foreground font-semibold">
                  {isNl ? 'Totale Blauwdruk Voortgang' : 'Overall Blueprint Progress'}
                </div>
                <div className="text-xl font-bold text-primary">
                  {onlineBlueprint.overall_pct || 0}%
                  <span className="text-xs font-mono text-muted-foreground ml-2">
                    ({onlineBlueprint.completed_checks_count || 0}/{onlineBlueprint.total_checks_count || 0} checks)
                  </span>
                </div>
              </div>
            </div>
            <div>
              <button
                type="button"
                className="text-xs font-semibold text-primary hover:underline inline-flex items-center gap-1"
                onClick={() => setShowSiteGoalModels(v => !v)}
              >
                {showSiteGoalModels ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
                <span>{isNl ? 'Bekijk 4 Sitedoel-Modellen (Tabel 2-1)' : 'View 4 Site Goal Models (Table 2-1)'}</span>
              </button>
              {showSiteGoalModels && (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-2.5 mt-2.5">
                  {(onlineBlueprint.site_goal_models || []).map(goal => (
                    <div key={goal.id} className="rounded-lg border border-border bg-muted p-2.5 text-xs">
                      <div className="font-bold text-foreground">{isNl ? goal.title_nl : goal.title_en}</div>
                      <p className="text-muted-foreground mt-0.5">{isNl ? goal.purpose_nl : goal.purpose_en}</p>
                      <div className="text-[11px] font-mono text-primary mt-1">
                        {isNl ? goal.primary_metric_nl : goal.primary_metric_en}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* 10-Step Horizontal Progress Rail */}
          <div className="cp-vtree-step-rail" aria-label={isNl ? 'Stappen 1 tot 10' : 'Steps 1 to 10'}>
            {onlineSteps.map(step => {
              const sMeta = getStatusMeta(step.status);
              const isSelected = activeOnlineStep?.id === step.id;
              return (
                <button
                  key={step.id}
                  type="button"
                  data-testid={`step-pill-${step.id}`}
                  aria-current={isSelected ? 'step' : undefined}
                  className={`cp-vtree-step-pill ${isSelected ? 'is-selected' : ''}`}
                  onClick={() => setSelectedStepId(step.id)}
                >
                  <div className="w-full flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-primary">{step.id}</span>
                    <span className={`cp-vtree-badge tone-${sMeta.tone} !text-[10px] !py-0.5 !px-2`}>
                      {step.checked_count}/{step.total_checks}
                    </span>
                  </div>
                  <span className="text-xs font-semibold line-clamp-2">
                    {(isNl ? step.title_nl : step.title_en).replace(/^St[ae]p\s+\d+\s+—\s+/i, '')}
                  </span>
                </button>
              );
            })}
          </div>

          {/* Focused Step Workspace Card */}
          {activeOnlineStep && (
            <article className="cp-vtree-card space-y-5" data-testid="active-step-card">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2 mb-1.5">
                    <span className="font-mono text-xs font-bold text-primary">{activeOnlineStep.id}</span>
                    <span className="cp-vtree-badge tone-neutral">
                      {activeOnlineStep.part_ref} · Ch. {(activeOnlineStep.book_chapters || []).join(', ')}
                    </span>
                    <span className={`cp-vtree-badge tone-${getStatusMeta(activeOnlineStep.status).tone}`}>
                      {isNl ? getStatusMeta(activeOnlineStep.status).nl : getStatusMeta(activeOnlineStep.status).en}
                    </span>
                    <span className={`cp-vtree-badge ${activeOnlineStep.upstream_ready ? 'tone-success' : 'tone-warning'}`}>
                      {activeOnlineStep.upstream_ready
                        ? isNl ? 'Voorstappen gereed' : 'Upstream Ready'
                        : isNl ? 'Wacht op eerdere stap' : 'Start upstream first'}
                    </span>
                  </div>
                  <h2 className="text-xl font-bold">
                    {isNl ? activeOnlineStep.title_nl : activeOnlineStep.title_en}
                  </h2>
                  <p className="text-sm text-muted-foreground mt-1 max-w-3xl">
                    {isNl ? activeOnlineStep.goal_nl : activeOnlineStep.goal_en}
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  {activeStepIndex > 0 && (
                    <button
                      type="button"
                      className="cp-vtree-btn is-secondary !min-h-[36px]"
                      onClick={() => setSelectedStepId(onlineSteps[activeStepIndex - 1].id)}
                    >
                      <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                      <span>{isNl ? 'Vorige' : 'Prev'}</span>
                    </button>
                  )}
                  {activeStepIndex >= 0 && activeStepIndex < onlineSteps.length - 1 && (
                    <button
                      type="button"
                      className="cp-vtree-btn !min-h-[36px]"
                      onClick={() => setSelectedStepId(onlineSteps[activeStepIndex + 1].id)}
                    >
                      <span>{isNl ? 'Volgende stap' : 'Next step'}</span>
                      <ArrowRight className="h-4 w-4" aria-hidden="true" />
                    </button>
                  )}
                </div>
              </div>

              {/* Input -> Output Sequential Chain */}
              {(activeOnlineStep.inputs_from_steps?.length > 0 || activeOnlineStep.outputs_to_steps?.length > 0) && (
                <div className="flex flex-wrap items-center gap-2 text-xs rounded-xl border border-border bg-muted px-3.5 py-2.5">
                  {activeOnlineStep.inputs_from_steps?.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1.5 mr-3">
                      <span className="font-semibold text-muted-foreground">
                        {isNl ? 'Input van:' : 'Input from:'}
                      </span>
                      {activeOnlineStep.inputs_from_steps.map(inId => (
                        <button
                          key={inId}
                          type="button"
                          className="cp-vtree-badge tone-neutral hover:border-primary"
                          onClick={() => setSelectedStepId(inId)}
                        >
                          ← {inId}
                        </button>
                      ))}
                    </div>
                  )}
                  {activeOnlineStep.outputs_to_steps?.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-semibold text-muted-foreground">
                        {isNl ? 'Voedt stap:' : 'Feeds step:'}
                      </span>
                      {activeOnlineStep.outputs_to_steps.map(outId => (
                        <button
                          key={outId}
                          type="button"
                          data-testid={`chain-next-${outId}`}
                          className="cp-vtree-badge tone-progress hover:border-primary"
                          onClick={() => setSelectedStepId(outId)}
                        >
                          {outId} →
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* Interactive Checklist + Frameworks & Pitfalls */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                <div className="lg:col-span-7 space-y-2.5">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold">
                      {isNl ? 'Uitvoerbare Controlelijst' : 'Actionable Launch Checklist'}
                    </h3>
                    <span className="text-xs font-mono text-muted-foreground">
                      {activeOnlineStep.checked_count}/{activeOnlineStep.total_checks} ({activeOnlineStep.checklist_pct}%)
                    </span>
                  </div>
                  <div className="cp-vtree-checklist">
                    {(activeOnlineStep.checklist || []).map(item => (
                      <label
                        key={item.id}
                        className={`cp-vtree-check-row ${item.checked ? 'is-checked' : ''}`}
                      >
                        <input
                          type="checkbox"
                          data-testid={`step-check-${item.id}`}
                          checked={Boolean(item.checked)}
                          disabled={savingCheckId === item.id}
                          onChange={() => handleToggleStepCheck(item.id)}
                        />
                        <div className="min-w-0">
                          <div className="text-sm font-semibold">
                            {isNl ? item.title_nl : item.title_en}
                          </div>
                          <p className="text-xs text-muted-foreground mt-0.5">
                            {isNl ? item.guidance_nl : item.guidance_en}
                          </p>
                        </div>
                      </label>
                    ))}
                  </div>
                </div>

                <div className="lg:col-span-5 space-y-4">
                  <div className="rounded-xl border border-border bg-muted p-4 space-y-2">
                    <h3 className="text-sm font-bold">
                      {isNl ? 'Kernmodellen & Regels' : 'Core Frameworks & Benchmarks'}
                    </h3>
                    <ul className="space-y-1.5 text-xs text-muted-foreground list-disc pl-4">
                      {(isNl ? activeOnlineStep.frameworks_nl : activeOnlineStep.frameworks_en).map(fw => (
                        <li key={fw}>{fw}</li>
                      ))}
                    </ul>
                  </div>

                  <div className="rounded-xl border border-amber-500/35 bg-amber-500/5 p-4 space-y-2">
                    <h3 className="text-sm font-bold flex items-center gap-1.5 text-amber-600 dark:text-amber-300">
                      <AlertTriangle className="h-4 w-4" aria-hidden="true" />
                      <span>{isNl ? 'Valkuilen om te vermijden' : 'Pitfalls to Avoid'}</span>
                    </h3>
                    <ul className="space-y-1.5 text-xs text-muted-foreground list-disc pl-4">
                      {(isNl ? activeOnlineStep.pitfalls_nl : activeOnlineStep.pitfalls_en).map(pf => (
                        <li key={pf}>{pf}</li>
                      ))}
                    </ul>
                  </div>

                  {/* Cross-links to Chapters, Benchmarks, Dual-Axis Tree Playbooks & Workspace Route */}
                  {activeOnlineStep.key_formulas?.length > 0 && (
                    <div className="rounded-xl border border-border bg-muted p-4 space-y-2">
                      <h3 className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                        {isNl ? 'Kernformules & Drempelwaarden' : 'Key Formulas & Concrete Benchmarks'}
                      </h3>
                      <div className="space-y-1.5">
                        {activeOnlineStep.key_formulas.map(fx => (
                          <div key={fx.name_en || fx.name} className="rounded-lg border border-border bg-card px-3 py-2 text-xs">
                            <div className="font-semibold text-foreground">{isNl ? (fx.name_nl || fx.name) : (fx.name_en || fx.name)}</div>
                            <div className="font-mono text-primary mt-0.5">{isNl ? (fx.expression_nl || fx.expression) : (fx.expression_en || fx.expression)}</div>
                            <div className="text-muted-foreground mt-0.5">{isNl ? (fx.benchmark_nl || fx.benchmark) : (fx.benchmark_en || fx.benchmark)}</div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {activeOnlineStep.chapter_refs?.length > 0 && (
                    <div className="rounded-xl border border-border bg-card p-4 space-y-2">
                      <h3 className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                        {isNl ? 'Diepgang per Boekhoofdstuk (Volledige Matrices & Cases)' : 'Source Chapter Deep-Dives (Full Matrices & Cases)'}
                      </h3>
                      <div className="flex flex-wrap gap-1.5">
                        {activeOnlineStep.chapter_refs.map(chRef => (
                          <button
                            key={chRef.id}
                            type="button"
                            data-testid={`open-chapter-${chRef.id}`}
                            className="cp-vtree-btn is-secondary !min-h-[30px] !py-1 !px-2.5 text-xs"
                            onClick={() => openChapter(chRef.id)}
                          >
                            <BookOpen className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
                            <span>{chRef.id}</span>
                          </button>
                        ))}
                      </div>
                    </div>
                  )}

                  <div className="rounded-xl border border-border bg-card p-4 space-y-2.5">
                    <h3 className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                      {isNl ? 'Gekoppelde Playbooks & Werkruimte' : 'Linked Dual-Axis Playbooks & Workspace'}
                    </h3>
                    <div className="flex flex-wrap gap-1.5">
                      {(activeOnlineStep.linked_tree_nodes || []).map(nid => (
                        <button
                          key={nid}
                          type="button"
                          data-testid={`step-playbook-${nid}`}
                          className="cp-vtree-btn is-secondary !min-h-[32px] !py-1 !px-2.5 text-xs"
                          onClick={() => openPlaybook(nid)}
                        >
                          <BookOpen className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>{nid}</span>
                        </button>
                      ))}
                    </div>
                    {activeOnlineStep.primary_route && (
                      <Link
                        to={activeOnlineStep.primary_route}
                        className="cp-vtree-btn w-full no-underline mt-2"
                      >
                        <span>
                          {isNl ? 'Open gekoppelde Changepreneurship-stap' : 'Open Linked Changepreneurship Step'}
                        </span>
                        <ArrowRight className="h-4 w-4" aria-hidden="true" />
                      </Link>
                    )}
                  </div>
                </div>
              </div>
            </article>
          )}

          {/* Filtered Roadmap Cards Overview */}
          <div className="space-y-2.5">
            <h2 className="text-sm font-bold uppercase tracking-wider text-muted-foreground">
              {isNl ? `Alle Lanceerstappen (${filteredOnlineSteps.length}/10)` : `All Launch Steps (${filteredOnlineSteps.length}/10)`}
            </h2>
            <div className="cp-vtree-roadmap-grid">
              {filteredOnlineSteps.map(step => {
                const sMeta = getStatusMeta(step.status);
                return (
                  <button
                    key={step.id}
                    type="button"
                    className={`cp-vtree-card text-left hover:border-primary transition-colors ${
                      activeOnlineStep?.id === step.id ? 'border-primary' : ''
                    }`}
                    onClick={() => setSelectedStepId(step.id)}
                  >
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <span className="font-mono text-xs font-bold text-primary">
                        {step.id} · Ch. {(step.book_chapters || []).join(', ')}
                      </span>
                      <span className={`cp-vtree-badge tone-${sMeta.tone}`}>
                        {step.checked_count}/{step.total_checks} · {isNl ? sMeta.nl : sMeta.en}
                      </span>
                    </div>
                    <div className="text-sm font-bold">{isNl ? step.title_nl : step.title_en}</div>
                    <p className="text-xs text-muted-foreground mt-1 line-clamp-2">
                      {isNl ? step.goal_nl : step.goal_en}
                    </p>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Ch. 18 Master Launch QA: 10 Must-Have Website Features */}
          <div className="cp-vtree-card">
            <button
              type="button"
              className="w-full flex items-center justify-between gap-2 text-left"
              aria-expanded={showSiteQaFeatures}
              onClick={() => setShowSiteQaFeatures(v => !v)}
            >
              <div>
                <h2 className="text-base font-bold">
                  {isNl
                    ? 'Ch. 18 — 10 Onmisbare Website-Pijlers (Master Pre-Launch QA)'
                    : 'Ch. 18 — 10 Must-Have Website Features (Master Pre-Launch QA)'}
                </h2>
                <p className="text-xs text-muted-foreground mt-0.5">
                  {isNl
                    ? 'De definitieve 10-punts eindcontrole vóór publieke schaling.'
                    : 'Final 10-point customer trust and readiness benchmark before scaling traffic.'}
                </p>
              </div>
              {showSiteQaFeatures ? <ChevronDown className="h-4 w-4 shrink-0" /> : <ChevronRight className="h-4 w-4 shrink-0" />}
            </button>
            {showSiteQaFeatures && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mt-4">
                {(onlineBlueprint.ten_must_have_features || []).map(feat => (
                  <div key={feat.id} className="rounded-lg border border-border bg-muted p-3">
                    <div className="text-xs font-bold text-primary">#{feat.number} · {isNl ? feat.title_nl : feat.title_en}</div>
                    <p className="text-xs text-muted-foreground mt-1">{isNl ? feat.detail_nl : feat.detail_en}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>
      ) : viewMode === 'chapters' ? (
        <section className="space-y-5" data-testid="book-chapters-view" aria-label={isNl ? '19 Hoofdstukken Encyclopedie' : '19-Chapter Book Encyclopedia'}>
          {/* Encyclopedia Summary + Part Filter Chips */}
          <div className="cp-vtree-card space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-bold">
                  {isNl
                    ? 'Alle 6 Delen & 19 Hoofdstukken (Volledige 408-pagina kennisbank)'
                    : 'All 6 Book Parts & 19 Chapters (Complete 408-Page Knowledge Base)'}
                </h2>
                <p className="text-xs text-muted-foreground mt-0.5">
                  {isNl
                    ? `${encyclopediaStats.total_rules || 0} concrete regels · ${encyclopediaStats.total_matrices || 0} beslistabellen · ${encyclopediaStats.total_procedures || 0} werkprocedures · ${encyclopediaStats.total_sections_covered || 0} boeksecties · ${encyclopediaStats.total_formulas || 0} formules/normen · ${encyclopediaStats.total_cases || 0} praktijkcases`
                    : `${encyclopediaStats.total_rules || 0} operational rules · ${encyclopediaStats.total_matrices || 0} decision matrices · ${encyclopediaStats.total_procedures || 0} procedures · ${encyclopediaStats.total_sections_covered || 0} book sections · ${encyclopediaStats.total_formulas || 0} formulas & benchmarks · ${encyclopediaStats.total_cases || 0} case lessons`}
                </p>
              </div>
              <span className="cp-vtree-badge tone-progress">
                {filteredChapters.length}/19 {isNl ? 'hoofdstukken' : 'chapters'}
              </span>
            </div>

            <div className="cp-vtree-chip-group">
              <button
                type="button"
                data-testid="part-filter-all"
                className={`cp-vtree-chip ${partFilter === 'all' ? 'is-selected' : ''}`}
                onClick={() => setPartFilter('all')}
              >
                {isNl ? 'Alle 6 delen (H1–H19)' : 'All 6 Parts (Ch. 1–19)'}
              </button>
              {bookParts.map(part => (
                <button
                  key={part.id}
                  type="button"
                  data-testid={`part-filter-${part.id}`}
                  className={`cp-vtree-chip ${partFilter === part.id ? 'is-selected' : ''}`}
                  onClick={() => setPartFilter(part.id)}
                >
                  {isNl ? part.title_nl : part.title_en}
                </button>
              ))}
            </div>
          </div>

          <div className="cp-vtree-chapter-grid">
            {filteredChapters.map(ch => (
              <article
                key={ch.id}
                data-testid={`chapter-card-${ch.id}`}
                className="cp-vtree-card flex flex-col justify-between gap-3"
              >
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-primary">
                      {ch.id} · {ch.part_id}
                    </span>
                    <span className="cp-vtree-badge tone-neutral">
                      {ch.rules_count} {isNl ? 'regels' : 'rules'} · {ch.matrices_count} {isNl ? 'tabellen' : 'matrices'} · {ch.procedures_count || 0} {isNl ? 'procs' : 'procs'} · {ch.progress_pct}%
                    </span>
                  </div>
                  <h3 className="text-base font-bold">{isNl ? ch.title_nl : ch.title_en}</h3>
                  <p className="text-xs text-muted-foreground">{isNl ? ch.summary_nl : ch.summary_en}</p>
                </div>

                <div className="space-y-2.5">
                  <div className="flex flex-wrap gap-1.5">
                    {(ch.linked_steps || []).map(sid => (
                      <button
                        key={sid}
                        type="button"
                        className="cp-vtree-badge tone-progress hover:border-primary"
                        onClick={() => {
                          setSelectedStepId(sid);
                          setViewMode('steps');
                        }}
                      >
                        {sid}
                      </button>
                    ))}
                  </div>
                  <button
                    type="button"
                    data-testid={`open-chapter-card-${ch.id}`}
                    className="cp-vtree-btn w-full !min-h-[36px]"
                    onClick={() => openChapter(ch.id)}
                  >
                    <BookOpen className="h-4 w-4" aria-hidden="true" />
                    <span>
                      {isNl
                        ? `Open Volledig Hoofdstuk (${ch.matrices_count} matrices)`
                        : `Read Full Chapter Blueprint (${ch.matrices_count} matrices)`}
                    </span>
                  </button>
                </div>
              </article>
            ))}
          </div>
        </section>
      ) : viewMode === 'graph' ? (
        <section className="space-y-5" data-testid="knowledge-graph-view" aria-label={isNl ? 'Verbonden Kennisgraaf' : 'Connected Knowledge Graph'}>
          {/* Graph Summary & Filters */}
          <div className="cp-vtree-card space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-bold">
                  {isNl
                    ? 'Verbonden Kennisgraaf & Doorwerking (Vraag X -> Feit -> Vraag Y -> Vraag Z)'
                    : 'Unified Knowledge & Propagation Graph (Question X -> Fact -> Question Y -> Question Z)'}
                </h2>
                <p className="text-xs text-muted-foreground mt-0.5">
                  {isNl
                    ? `${knowledgeGraph?.summary?.populated_facts || 0}/${knowledgeGraph?.summary?.total_facts || 0} gevulde feiten · ${knowledgeGraph?.summary?.computed_formulas_count || 0} live formules · ${knowledgeGraph?.summary?.stale_nodes_count || 0} verouderde herzieningen · ${knowledgeGraph?.summary?.contradictions_count || 0} tegenstrijdigheden`
                    : `${knowledgeGraph?.summary?.populated_facts || 0}/${knowledgeGraph?.summary?.total_facts || 0} populated facts · ${knowledgeGraph?.summary?.computed_formulas_count || 0} live formulas · ${knowledgeGraph?.summary?.stale_nodes_count || 0} stale reviews · ${knowledgeGraph?.summary?.contradictions_count || 0} contradictions`}
                </p>
              </div>
              <button
                type="button"
                className={`cp-vtree-chip ${graphStaleOnly ? 'is-selected' : ''}`}
                data-testid="graph-stale-only-toggle"
                onClick={() => setGraphStaleOnly(prev => !prev)}
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                <span>
                  {isNl
                    ? `Alleen verouderd (${knowledgeGraph?.summary?.stale_nodes_count || 0})`
                    : `Stale only (${knowledgeGraph?.summary?.stale_nodes_count || 0})`}
                </span>
              </button>
            </div>

            <div className="cp-vtree-chip-group">
              <button
                type="button"
                className={`cp-vtree-chip ${graphDomainFilter === 'all' ? 'is-selected' : ''}`}
                onClick={() => setGraphDomainFilter('all')}
              >
                {isNl ? 'Alle domeinen' : 'All domains'}
              </button>
              {(knowledgeGraph?.domains || []).map(dom => (
                <button
                  key={dom.id}
                  type="button"
                  className={`cp-vtree-chip ${graphDomainFilter === dom.id ? 'is-selected' : ''}`}
                  onClick={() => setGraphDomainFilter(dom.id)}
                >
                  {isNl ? dom.title_nl : dom.title_en}
                </button>
              ))}
            </div>
          </div>

          {/* Active Cross-Phase Contradictions */}
          {knowledgeGraph?.cross_phase_contradictions?.length > 0 && (
            <div className="cp-vtree-card border-amber-500/40 bg-amber-500/5 space-y-2" data-testid="graph-contradictions-panel">
              <h3 className="text-sm font-bold flex items-center gap-2 text-amber-600 dark:text-amber-300">
                <AlertTriangle className="h-4 w-4" aria-hidden="true" />
                <span>{isNl ? 'Gedetecteerde Cross-Phase Tegenstrijdigheden' : 'Cross-Phase Contradictions Detected'}</span>
              </h3>
              <div className="space-y-2">
                {knowledgeGraph.cross_phase_contradictions.map(con => (
                  <div key={con.id} className="rounded-lg border border-amber-500/30 bg-card p-3 text-xs space-y-1">
                    <div className="font-bold">{isNl ? con.title_nl : con.title_en}</div>
                    <p className="text-muted-foreground">{isNl ? con.explanation_nl : con.explanation_en}</p>
                    <div className="flex flex-wrap gap-1 pt-0.5">
                      {(con.nodes || []).map(nid => (
                        <span key={nid} className="cp-vtree-badge tone-warning font-mono">{nid}</span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="cp-vtree-graph-grid">
            {/* Left Fact List */}
            <div className="space-y-2">
              {filteredGraphFacts.map(fact => (
                <button
                  key={fact.id}
                  type="button"
                  data-testid={`graph-fact-card-${fact.id}`}
                  onClick={() => setSelectedFactId(fact.id)}
                  className={`w-full text-left cp-vtree-card transition ${activeFact?.id === fact.id ? 'border-primary ring-1 ring-primary' : ''}`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono text-[11px] font-bold text-primary">{fact.id}</span>
                    <div className="flex items-center gap-1.5">
                      {fact.is_stale_impacted && (
                        <span className="cp-vtree-badge tone-warning">{isNl ? 'Verouderd' : 'Stale'}</span>
                      )}
                      <span className={`cp-vtree-badge ${fact.populated ? 'tone-success' : 'tone-neutral'}`}>
                        {fact.populated ? (isNl ? 'Gevuld' : 'Populated') : (isNl ? 'Leeg' : 'Empty')}
                      </span>
                    </div>
                  </div>
                  <div className="font-semibold text-sm mt-1">{isNl ? fact.title_nl : fact.title_en}</div>
                  {fact.summary && (
                    <p className="text-xs text-muted-foreground mt-1 line-clamp-2">{fact.summary}</p>
                  )}
                  <div className="text-[11px] text-muted-foreground mt-1.5">
                    {fact.producers.length} {isNl ? 'bronnen' : 'sources'} → {fact.consumers.length} {isNl ? 'afnemers' : 'consumers'} · {fact.chapters.length} {isNl ? 'hoofdstukken' : 'chapters'}
                  </div>
                </button>
              ))}
            </div>

            {/* Right 3-Column X -> Y -> Z Chain Inspector */}
            {activeFact && (
              <div className="cp-vtree-card space-y-4" data-testid="graph-chain-inspector">
                <div>
                  <span className="font-mono text-xs font-bold text-primary">{activeFact.id}</span>
                  <h3 className="text-lg font-bold mt-0.5">{isNl ? activeFact.title_nl : activeFact.title_en}</h3>
                  {activeFact.summary && (
                    <p className="text-xs text-muted-foreground mt-1">{activeFact.summary}</p>
                  )}
                </div>

                <div className="cp-vtree-chain-3col">
                  <div className="rounded-lg border border-border bg-muted p-3 space-y-2">
                    <div className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                      {isNl ? '1. Upstream Bronnen (X)' : '1. Upstream Sources (X)'}
                    </div>
                    <ul className="space-y-1.5 text-xs">
                      {activeFact.producers.map(pid => {
                        const match = (activeFact.contributors || []).find(c => c.node_id === pid);
                        return (
                          <li key={pid} className="rounded border border-border bg-card px-2 py-1.5">
                            <div className="font-mono font-bold text-[11px] text-primary">{pid}</div>
                            {match?.summary && (
                              <div className="text-muted-foreground mt-0.5">{match.summary}</div>
                            )}
                          </li>
                        );
                      })}
                    </ul>
                  </div>

                  <div className="rounded-lg border border-border bg-muted p-3 space-y-2">
                    <div className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                      {isNl ? '2. Formules & Boekkennis (Y)' : '2. Formulas & Playbook (Y)'}
                    </div>
                    {activeFact.linked_formulas?.map(fx => (
                      <div key={fx.id} className="rounded border border-border bg-card px-2 py-1.5 text-xs">
                        <div className="font-semibold flex items-center gap-1">
                          <Calculator className="h-3 w-3 text-primary" aria-hidden="true" />
                          <span>{isNl ? fx.title_nl : fx.title_en}</span>
                        </div>
                        {fx.status === 'computed' ? (
                          <div className="font-mono text-[11px] text-primary mt-0.5">
                            {isNl ? fx.result_display_nl : fx.result_display_en}
                          </div>
                        ) : (
                          <div className="text-[11px] text-muted-foreground mt-0.5">
                            {isNl ? 'Wacht op cijferinvoer' : 'Awaiting numeric inputs'}
                          </div>
                        )}
                      </div>
                    ))}
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {activeFact.chapters.map(cid => (
                        <button
                          key={cid}
                          type="button"
                          className="cp-vtree-badge tone-progress hover:border-primary"
                          onClick={() => openChapter(cid)}
                        >
                          <BookOpen className="h-3 w-3 mr-1" aria-hidden="true" />
                          {cid}
                        </button>
                      ))}
                      {activeFact.playbook_nodes.map(nid => (
                        <button
                          key={nid}
                          type="button"
                          className="cp-vtree-badge tone-neutral hover:border-primary"
                          onClick={() => openPlaybook(nid)}
                        >
                          {nid}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="rounded-lg border border-border bg-muted p-3 space-y-2">
                    <div className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                      {isNl ? '3. Downstream & Drift (Z)' : '3. Downstream Targets (Z)'}
                    </div>
                    <ul className="space-y-1.5 text-xs">
                      {activeFact.consumers.map(cid => {
                        const staleMatch = (activeFact.stale_consumers || []).find(s => s.node_id === cid);
                        const isOb = cid.startsWith('OB-');
                        return (
                          <li key={cid} className="rounded border border-border bg-card px-2 py-1.5 space-y-1">
                            <div className="flex items-center justify-between gap-1">
                              {isOb ? (
                                <button
                                  type="button"
                                  className="font-mono font-bold text-[11px] text-primary hover:underline"
                                  onClick={() => {
                                    setSelectedStepId(cid);
                                    setViewMode('steps');
                                  }}
                                >
                                  {cid}
                                </button>
                              ) : (
                                <span className="font-mono font-bold text-[11px]">{cid}</span>
                              )}
                              {staleMatch && (
                                <span className="cp-vtree-badge tone-warning">{isNl ? 'Verouderd' : 'Stale'}</span>
                              )}
                            </div>
                            {staleMatch && (
                              <div className="space-y-1">
                                <p className="text-[11px] text-amber-600 dark:text-amber-300">
                                  {isNl ? staleMatch.reason_nl : staleMatch.reason_en}
                                </p>
                                <button
                                  type="button"
                                  disabled={acknowledgingNodeId === cid}
                                  data-testid={`acknowledge-stale-${cid}`}
                                  className="cp-vtree-btn is-secondary !min-h-[28px] text-[11px] w-full"
                                  onClick={() => handleAcknowledgeStaleNode(cid)}
                                >
                                  {isNl ? 'Markeer als herzien' : 'Mark as reviewed'}
                                </button>
                              </div>
                            )}
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                </div>
              </div>
            )}
          </div>
        </section>
      ) : (
        /* Dual-Axis Columns */
        <div className="cp-vtree-tracks">
          {axisFilter !== 'business' &&
            renderTrackColumn(tree?.tracks?.founder, filteredFounderNodes)}
          {axisFilter !== 'founder' &&
            renderTrackColumn(tree?.tracks?.business, filteredBusinessNodes)}
        </div>
      )}

      {/* Chapter Encyclopedia Deep-Dive Drawer */}
      {selectedChapterId && (
        <div
          className="cp-vtree-drawer-backdrop"
          onClick={e => {
            if (e.target === e.currentTarget) setSelectedChapterId(null);
          }}
        >
          <aside
            className="cp-vtree-drawer is-wide"
            role="dialog"
            aria-modal="true"
            data-testid="chapter-detail-drawer"
            aria-label={`Chapter ${selectedChapterId}`}
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <span className="font-mono text-xs font-bold text-primary">
                  {selectedChapterId} {chapterDetail?.part ? `· ${isNl ? chapterDetail.part.title_nl : chapterDetail.part.title_en}` : ''}
                </span>
                <h2 className="text-xl font-bold mt-0.5">
                  {chapterDetail?.chapter
                    ? isNl
                      ? chapterDetail.chapter.title_nl
                      : chapterDetail.chapter.title_en
                    : selectedChapterId}
                </h2>
              </div>
              <button
                type="button"
                data-testid="close-chapter-drawer-btn"
                className="cp-vtree-btn is-secondary !min-h-[36px] !px-2.5"
                onClick={() => setSelectedChapterId(null)}
                aria-label={isNl ? 'Sluit hoofdstuk' : 'Close chapter'}
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>

            {chapterLoading ? (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>{isNl ? 'Volledige hoofdstukblauwdruk laden...' : 'Loading complete chapter blueprint...'}</span>
              </div>
            ) : chapterDetail?.chapter ? (
              <>
                <p className="text-sm text-muted-foreground">
                  {isNl ? chapterDetail.chapter.summary_nl : chapterDetail.chapter.summary_en}
                </p>

                {/* Direct Jump to Linked OB Steps & Tree Playbooks */}
                <section className="rounded-xl border border-border bg-muted p-3.5 space-y-2">
                  <div className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                    {isNl ? 'Spring direct naar stap of Playbook' : 'Jump to Linked Steps & Playbooks'}
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {(chapterDetail.linked_steps_detail || []).map(st => (
                      <button
                        key={st.id}
                        type="button"
                        data-testid={`drawer-jump-step-${st.id}`}
                        className="cp-vtree-btn !min-h-[30px] !py-1 !px-2.5 text-xs"
                        onClick={() => {
                          setSelectedStepId(st.id);
                          setViewMode('steps');
                          setSelectedChapterId(null);
                        }}
                      >
                        <span>{st.id}</span>
                        <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    ))}
                    {(chapterDetail.chapter.linked_tree_nodes || []).map(nid => (
                      <button
                        key={nid}
                        type="button"
                        className="cp-vtree-btn is-secondary !min-h-[30px] !py-1 !px-2.5 text-xs"
                        onClick={() => {
                          setSelectedChapterId(null);
                          openPlaybook(nid);
                        }}
                      >
                        <BookOpen className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>{nid}</span>
                      </button>
                    ))}
                  </div>
                </section>

                {/* Covered Book Sections */}
                {(isNl ? chapterDetail.chapter.section_coverage_nl : chapterDetail.chapter.section_coverage_en)?.length > 0 && (
                  <section data-testid="chapter-sections-section" className="space-y-2">
                    <h3 className="text-sm font-bold">
                      {isNl ? 'Gedekte Boeksecties' : 'Covered Book Sections'}
                    </h3>
                    <div className="flex flex-wrap gap-1.5">
                      {(isNl ? chapterDetail.chapter.section_coverage_nl : chapterDetail.chapter.section_coverage_en).map(sec => (
                        <span key={sec} className="cp-vtree-badge tone-neutral">{sec}</span>
                      ))}
                    </div>
                  </section>
                )}

                {/* Operational Rules */}
                <section>
                  <h3 className="text-sm font-bold mb-2">
                    {isNl ? 'Operationele Regels & Standaarden' : 'Operational Rules & Playbook Standards'}
                  </h3>
                  <ul className="space-y-1.5 text-xs text-muted-foreground list-disc pl-5">
                    {(isNl ? chapterDetail.chapter.operational_rules_nl : chapterDetail.chapter.operational_rules_en).map(rule => (
                      <li key={rule}>{rule}</li>
                    ))}
                  </ul>
                </section>

                {/* Step-by-Step Procedures */}
                {chapterDetail.chapter.step_by_step_procedures?.length > 0 && (
                  <section data-testid="chapter-procedures-section" className="space-y-2.5">
                    <h3 className="text-sm font-bold">
                      {isNl ? 'Stapsgewijze Uitvoeringsprocedures' : 'Step-by-Step Operational Procedures'}
                    </h3>
                    {chapterDetail.chapter.step_by_step_procedures.map(proc => (
                      <div key={proc.title_en} className="rounded-lg border border-border bg-card p-3 space-y-1.5">
                        <div className="text-xs font-semibold text-primary">
                          {isNl ? proc.title_nl : proc.title_en}
                        </div>
                        <ol className="space-y-1 text-xs text-muted-foreground list-decimal pl-5">
                          {(isNl ? proc.steps_nl : proc.steps_en).map(step => (
                            <li key={step}>{step.replace(/^\d+\.\s*/, '')}</li>
                          ))}
                        </ol>
                      </div>
                    ))}
                  </section>
                )}

                {/* Structured Decision Matrices */}
                {(chapterDetail.chapter.decision_matrices || []).map(mat => (
                  <section key={mat.title_en} className="space-y-2">
                    <h3 className="text-sm font-bold">{isNl ? mat.title_nl : mat.title_en}</h3>
                    <div className="cp-vtree-table-wrap">
                      <table className="cp-vtree-table">
                        <thead>
                          <tr>
                            {(isNl ? mat.columns_nl : mat.columns_en).map(col => (
                              <th key={col}>{col}</th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {((isNl ? mat.rows_nl : mat.rows_en) || mat.rows || []).map((row, rIdx) => (
                            <tr key={`${mat.title_en}-r-${rIdx}`}>
                              {row.map((cell, cIdx) => (
                                <td key={`${mat.title_en}-r-${rIdx}-c-${cIdx}`}>{cell}</td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </section>
                ))}

                {/* Formulas & Concrete Benchmarks */}
                {chapterDetail.chapter.formulas_and_benchmarks?.length > 0 && (
                  <section className="space-y-2">
                    <h3 className="text-sm font-bold">
                      {isNl ? 'Formules, Drempelwaarden & Cijfers' : 'Formulas, Thresholds & Benchmarks'}
                    </h3>
                    <div className="space-y-2">
                      {chapterDetail.chapter.formulas_and_benchmarks.map(fx => (
                        <div key={fx.name_en || fx.name} className="rounded-lg border border-border bg-muted p-3 text-xs">
                          <div className="font-semibold text-foreground">{isNl ? (fx.name_nl || fx.name) : (fx.name_en || fx.name)}</div>
                          <div className="font-mono text-primary mt-0.5">{isNl ? (fx.expression_nl || fx.expression) : (fx.expression_en || fx.expression)}</div>
                          <div className="text-muted-foreground mt-0.5">{isNl ? (fx.benchmark_nl || fx.benchmark) : (fx.benchmark_en || fx.benchmark)}</div>
                        </div>
                      ))}
                    </div>
                  </section>
                )}

                {/* Entrepreneur Case-Study Lessons */}
                {chapterDetail.chapter.case_lessons?.length > 0 && (
                  <section className="space-y-2">
                    <h3 className="text-sm font-bold">
                      {isNl ? 'Praktijklessen van Ondernemers' : 'Entrepreneur Case-Study Lessons'}
                    </h3>
                    {chapterDetail.chapter.case_lessons.map(cs => (
                      <div key={cs.title} className="rounded-lg border border-border bg-card p-3 text-xs">
                        <div className="font-bold text-primary">{cs.title}</div>
                        <p className="text-muted-foreground mt-1">{isNl ? cs.lesson_nl : cs.lesson_en}</p>
                      </div>
                    ))}
                  </section>
                )}

                {/* Chapter Warnings */}
                <section className="rounded-xl border border-amber-500/35 bg-amber-500/5 p-3.5 space-y-1.5">
                  <h3 className="text-sm font-bold flex items-center gap-1.5 text-amber-600 dark:text-amber-300">
                    <AlertTriangle className="h-4 w-4" aria-hidden="true" />
                    <span>{isNl ? 'Kritieke Waarschuwingen' : 'Critical Pitfalls & Warnings'}</span>
                  </h3>
                  <ul className="space-y-1 text-xs list-disc pl-5 text-muted-foreground">
                    {(isNl ? chapterDetail.chapter.warnings_nl : chapterDetail.chapter.warnings_en).map(w => (
                      <li key={w}>{w}</li>
                    ))}
                  </ul>
                </section>
              </>
            ) : null}
          </aside>
        </div>
      )}

      {/* Playbook & Operational Pulse Drawer */}
      {selectedPlaybookId && (
        <div
          className="cp-vtree-drawer-backdrop"
          onClick={e => {
            if (e.target === e.currentTarget) setSelectedPlaybookId(null);
          }}
        >
          <aside className="cp-vtree-drawer" role="dialog" aria-modal="true" aria-label={`Playbook ${selectedPlaybookId}`}>
            <div className="flex items-start justify-between gap-3">
              <div>
                <span className="font-mono text-xs font-bold text-primary">
                  {selectedPlaybookId}
                </span>
                <h2 className="text-xl font-bold mt-0.5">
                  {playbookData?.node
                    ? isNl
                      ? playbookData.node.title_nl
                      : playbookData.node.title_en
                    : `Playbook ${selectedPlaybookId}`}
                </h2>
              </div>
              <button
                type="button"
                className="cp-vtree-btn is-secondary !min-h-[36px] !px-2.5"
                onClick={() => setSelectedPlaybookId(null)}
                aria-label={isNl ? 'Sluit playbook' : 'Close playbook'}
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>

            {playbookLoading ? (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>{isNl ? 'Playbook ophalen...' : 'Loading playbook...'}</span>
              </div>
            ) : playbookData?.playbook ? (
              <>
                {playbookData.playbook.inherited_from && (
                  <p className="text-xs text-muted-foreground">
                    {isNl
                      ? `Geërfd van hoofdnode ${playbookData.playbook.inherited_from}`
                      : `Inherited from parent node ${playbookData.playbook.inherited_from}`}
                  </p>
                )}

                {playbookData.playbook.core_patterns?.length > 0 && (
                  <section>
                    <h3 className="text-sm font-bold mb-2">
                      {isNl ? 'Kernpatronen & Regels' : 'Core Operational Patterns'}
                    </h3>
                    <ul className="space-y-1.5 text-sm list-disc pl-5">
                      {playbookData.playbook.core_patterns.map(p => (
                        <li key={p}>{p}</li>
                      ))}
                    </ul>
                  </section>
                )}

                {playbookData.playbook.checklists?.length > 0 && (
                  <section>
                    <h3 className="text-sm font-bold mb-2">
                      {isNl ? 'Actie- & Controlelijst' : 'Execution & Due-Diligence Checklists'}
                    </h3>
                    <ul className="space-y-1.5 text-sm list-disc pl-5">
                      {playbookData.playbook.checklists.map(item => (
                        <li key={item}>{item}</li>
                      ))}
                    </ul>
                  </section>
                )}

                {playbookData.playbook.formulas?.length > 0 && (
                  <section>
                    <h3 className="text-sm font-bold mb-2">
                      {isNl ? 'Formules & Benchmarks' : 'Formulas & Benchmarks'}
                    </h3>
                    <div className="space-y-2">
                      {playbookData.playbook.formulas.map(f => (
                        <div key={f.name} className="rounded-lg border border-border bg-muted p-3 text-xs">
                          <div className="font-semibold text-foreground">{f.name}</div>
                          <div className="font-mono text-primary mt-1">{f.expression}</div>
                          {f.benchmark && (
                            <div className="text-muted-foreground mt-1">{f.benchmark}</div>
                          )}
                        </div>
                      ))}
                    </div>
                  </section>
                )}

                {playbookData.playbook.common_failures?.length > 0 && (
                  <section>
                    <h3 className="text-sm font-bold mb-2 flex items-center gap-1.5 text-amber-600 dark:text-amber-300">
                      <AlertTriangle className="h-4 w-4" aria-hidden="true" />
                      <span>{isNl ? 'Veelgemaakte fouten' : 'Common Failure Traps'}</span>
                    </h3>
                    <ul className="space-y-1 text-xs list-disc pl-5 text-muted-foreground">
                      {playbookData.playbook.common_failures.map(f => (
                        <li key={f}>{f}</li>
                      ))}
                    </ul>
                  </section>
                )}
              </>
            ) : (
              <p className="text-sm text-muted-foreground">
                {isNl
                  ? 'Voor dit sub-onderdeel geldt het algemene domeinplaybook.'
                  : 'General domain guidance applies to this sub-node.'}
              </p>
            )}

            {/* Operational Node Pulse Form (GDPR Art. 9 safe) */}
            <form onSubmit={handleSavePulse} className="rounded-xl border border-border bg-muted p-4 space-y-3">
              <h3 className="text-sm font-bold">
                {isNl ? 'Operationele status bijwerken' : 'Update Operational Pulse'}
              </h3>
              <div>
                <label htmlFor="pulse-status" className="text-xs font-semibold block mb-1">
                  {isNl ? 'Status' : 'Status'}
                </label>
                <select
                  id="pulse-status"
                  className="cp-vtree-select w-full"
                  value={pulseStatus}
                  onChange={e => setPulseStatus(e.target.value)}
                >
                  <option value="unassessed">{isNl ? 'Niet getoetst' : 'Unassessed'}</option>
                  <option value="gap">{isNl ? 'Aandachtspunt' : 'Gap'}</option>
                  <option value="in_progress">{isNl ? 'In uitvoering' : 'In progress'}</option>
                  <option value="validated">{isNl ? 'Gevalideerd' : 'Validated'}</option>
                  <option value="blocked">{isNl ? 'Geblokkeerd' : 'Blocked'}</option>
                </select>
              </div>
              <div>
                <label htmlFor="pulse-note" className="text-xs font-semibold block mb-1">
                  {isNl
                    ? 'Operationele notitie (geen medische/privégegevens)'
                    : 'Operational note (no medical or sensitive personal data)'}
                </label>
                <textarea
                  id="pulse-note"
                  rows={2}
                  maxLength={280}
                  value={pulseNote}
                  onChange={e => setPulseNote(e.target.value)}
                  className="w-full rounded-lg border border-border bg-card p-2 text-sm text-foreground"
                  placeholder={isNl ? 'Bijv. 15-punts DD opgevraagd bij verkoper' : 'e.g. Requested 15-pt DD records from seller'}
                />
              </div>
              {pulseError && (
                <p className="text-xs text-rose-600 dark:text-rose-300" role="alert">
                  {pulseError}
                </p>
              )}
              <button
                type="submit"
                disabled={savingPulse}
                className="cp-vtree-btn w-full"
                data-testid="save-node-pulse-btn"
              >
                {savingPulse && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
                <span>{isNl ? 'Status opslaan' : 'Save operational status'}</span>
              </button>
            </form>
          </aside>
        </div>
      )}
    </div>
  );
}
