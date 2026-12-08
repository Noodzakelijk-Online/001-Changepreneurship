/**
 * VentureEnvironmentPage — TASK-07 + S2-2
 * Route: /venture-environment
 *
 * S2-2: Phase 6 working workspace with 12 component modules.
 * CEO §6: "Can we build the necessary business components so the venture can actually function?"
 */
import React, { useEffect, useState } from 'react'
import { Link } from 'react-router'
import {
  ArrowLeft,
  ArrowRight,
  BadgeCheck,
  Building2,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  DollarSign,
  Loader2,
  MapPin,
  RefreshCw,
  ShieldAlert,
  Wrench,
  Target,
  Rocket,
  CalendarDays,
  AlertCircle,
  ClipboardList,
  FileText,
  Users,
  BarChart2,
  Zap,
  Settings,
  ExternalLink,
  CheckCheck,
  Download,
} from 'lucide-react'
import { Button } from '@/components/ui/button.jsx'
import apiService from '@/services/api.js'
import { downloadDeliverableExport } from '@/services/deliverableExport.js'
import PitchDeckViewer from '@/components/phase6/PitchDeckViewer.jsx'
import {
  AUDIENCE_DOCUMENT_TARGETS,
  audienceDocumentMarkdown,
  generateAudienceDocument,
  isAudienceDocumentStale,
} from '@/lib/audienceDocument.js'

// ── Module icon map ───────────────────────────────────────────────────────────
const MODULE_ICONS = {
  venture_summary:       Target,
  business_plan:         FileText,
  pitch_materials:       Rocket,
  financial_model:       DollarSign,
  task_board:            ClipboardList,
  sops_workflows:        Settings,
  outreach_templates:    Users,
  risk_register:         ShieldAlert,
  dashboard_metrics:     BarChart2,
  tool_recommendations:  Zap,
  evidence_decisions:    CheckCheck,
  roadmap_preview:       CalendarDays,
}

// ── Status styles ─────────────────────────────────────────────────────────────
const STATUS_STYLE = {
  COMPLETE:   { label: 'Complete',      color: 'text-emerald-700',       bg: 'bg-emerald-500/10 border-emerald-500/25', dot: 'bg-success' },
  PARTIAL:    { label: 'Partial',       color: 'text-amber-800',         bg: 'bg-yellow-500/10  border-yellow-500/25',  dot: 'bg-yellow-500'  },
  DRAFT:      { label: 'Draft',         color: 'text-sky-700',           bg: 'bg-sky-500/10     border-sky-500/25',     dot: 'bg-sky-500'     },
  APPROVED:   { label: 'Approved',      color: 'text-emerald-700',       bg: 'bg-emerald-500/10 border-emerald-500/25', dot: 'bg-emerald-500' },
  MISSING:    { label: 'Missing',       color: 'text-muted-foreground',  bg: 'bg-muted/40       border-border',         dot: 'bg-muted-foreground' },
  BLOCKED:    { label: 'Blocked',       color: 'text-red-700',           bg: 'bg-red-500/10     border-red-500/25',     dot: 'bg-red-500'     },
  PLANNED:    { label: 'Planned',       color: 'text-muted-foreground',  bg: 'bg-muted/30       border-border',         dot: 'bg-muted-foreground' },
  STALE:      { label: 'Needs refresh', color: 'text-amber-800',         bg: 'bg-amber-500/10   border-amber-500/25',   dot: 'bg-amber-500' },
}

// ── Decision display config ───────────────────────────────────────────────────
const DECISION_META = {
  PROCEED_TO_PROTOTYPE:    { label: 'Ready to Prototype',      color: 'text-emerald-700', bg: 'bg-emerald-500/10 border-emerald-500/20', icon: Rocket    },
  REVISE_COMPONENTS:       { label: 'Revise Components',       color: 'text-amber-800',  bg: 'bg-yellow-500/10  border-yellow-500/20',  icon: Wrench    },
  SEEK_PROFESSIONAL_SUPPORT:{ label: 'Seek Professional Support', color: 'text-primary', bg: 'bg-primary/10 border-primary/20', icon: ShieldAlert },
  PAUSE_AND_VALIDATE:      { label: 'Pause & Validate',        color: 'text-red-700',     bg: 'bg-red-500/10     border-red-500/20',     icon: AlertCircle },
}

// ── Component module card ─────────────────────────────────────────────────────
function ModuleCard({ module, onOpenDocuments }) {
  const [expanded, setExpanded] = useState(false)
  const IconComp = MODULE_ICONS[module.id] || FileText
  const st = STATUS_STYLE[module.status] || STATUS_STYLE.MISSING
  const hasPreview = module.preview && Object.keys(module.preview).length > 0

  return (
    <div className={`rounded-xl border transition-colors ${st.bg}`} data-testid={`module-${module.id}`}>
      <div className="px-4 py-3">
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-start gap-3">
            <div className="rounded-lg p-1.5 bg-muted mt-0.5">
              <IconComp className={`h-4 w-4 ${st.color}`} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-semibold text-foreground">{module.title}</span>
                <span className={`text-xs font-bold uppercase px-1.5 py-0.5 rounded border ${st.bg} ${st.color}`}>
                  {st.label}
                </span>
              </div>
              <p className="text-xs text-muted-foreground mt-0.5 leading-relaxed">{module.description}</p>
              {module.missing_because && !module.exists && (
                <p className="text-xs text-muted-foreground mt-1 italic">{module.missing_because}</p>
              )}
            </div>
          </div>
          {hasPreview && (
            <button
              type="button" aria-expanded={expanded} aria-label={`${expanded ? 'Hide' : 'Preview'} ${module.title}`}
              onClick={() => setExpanded(v => !v)}
              className="cp-icon-button"
            >
              {expanded ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
            </button>
          )}
        </div>

        {/* Preview expansion */}
        {expanded && hasPreview && (
          <div className="mt-3 pt-3 border-t border-border">
            {Object.entries(module.preview).map(([k, v]) => {
              if (v === null || v === undefined) return null
              const label = k.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())
              const display = Array.isArray(v) ? v.join(', ') : String(v)
              if (!display.trim()) return null
              return (
                <div key={k} className="mb-2">
                  <span className="text-xs text-muted-foreground uppercase tracking-wide">{label}: </span>
                  <span className="text-xs text-foreground">{display}</span>
                </div>
              )
            })}
          </div>
        )}

        {/* Action button */}
        <div className="mt-3">
          {module.action ? (
            <Link
              to={module.action.url || '#'}
              onClick={() => {
                if (module.action.url?.includes('tab=documents')) onOpenDocuments?.()
              }}
              className={`inline-flex items-center gap-1 text-xs font-medium transition-colors hover:underline ${st.color}`}
            >
              <ArrowRight className="h-3 w-3" />
              {module.action.label}
            </Link>
          ) : module.status === 'MISSING' ? (
            <Link
              to="/assessment"
              className="inline-flex items-center gap-1 text-xs font-medium text-amber-800 hover:text-amber-800 transition-colors hover:underline"
            >
              <ArrowRight className="h-3 w-3" />
              Complete required phases to unlock
            </Link>
          ) : null}
        </div>
      </div>
    </div>
  )
}

// ── Section card (for Phase 6 detailed view) ─────────────────────────────────
function SectionCard({ icon: Icon, title, fields, collapsed: initCollapsed = false }) {
  const [open, setOpen] = useState(!initCollapsed)
  const hasContent = Object.values(fields).some(v => v && String(v).trim())
  if (!hasContent) return null
  return (
    <div className="bg-card border border-border rounded-xl overflow-hidden">
      <button
        onClick={() => setOpen(v => !v)}
        className="w-full flex items-center justify-between px-5 py-3.5 group hover:bg-muted transition-colors"
      >
        <div className="flex items-center gap-2.5">
          <Icon className="h-4 w-4 text-primary" />
          <span className="text-sm font-semibold text-foreground">{title}</span>
        </div>
        {open
          ? <ChevronDown className="h-4 w-4 text-muted-foreground group-hover:text-foreground" />
          : <ChevronRight className="h-4 w-4 text-muted-foreground group-hover:text-foreground" />}
      </button>
      {open && (
        <div className="border-t border-border px-5 py-4 grid grid-cols-1 md:grid-cols-2 gap-4">
          {Object.entries(fields).map(([key, val]) => {
            if (!val || !String(val).trim()) return null
            const label = key.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())
            return (
              <div key={key}>
                <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-1">{label}</p>
                <p className="text-sm text-foreground leading-relaxed">{val}</p>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

export default function VentureEnvironmentPage() {
  const [env, setEnv] = useState(null)
  const [workspace, setWorkspace] = useState(null)
  const [documents, setDocuments] = useState([])
  const [audienceTarget, setAudienceTarget] = useState('MENTOR_BRIEF')
  const [brandingMode, setBrandingMode] = useState('NO_BRANDING')
  const [brandName, setBrandName] = useState('')
  const [generatedAudience, setGeneratedAudience] = useState(null)
  const [audienceError, setAudienceError] = useState('')
  const [serverExportingFormat, setServerExportingFormat] = useState(null)
  const [serverExportError, setServerExportError] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [tab, setTab] = useState(() => new URLSearchParams(window.location.search).get('tab') || 'workspace')

  const load = async () => {
    setLoading(true); setError(null)
    try {
      const [workspaceRes, envRes, documentsRes] = await Promise.all([
        apiService.request('/v1/venture-environment/workspace'),
        apiService.request('/v1/phase6/environment'),
        apiService.request('/v1/phase6/documents'),
      ])
      if (workspaceRes.success) setWorkspace(workspaceRes.data)
      if (envRes.success && envRes.data?.environment) setEnv(envRes.data.environment)
      if (documentsRes.success) setDocuments(documentsRes.data?.documents || [])
    } catch {
      setError('Could not load venture environment.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  const decisionMeta = env?.decision ? (DECISION_META[env.decision] || DECISION_META.REVISE_COMPONENTS) : null
  const DecisionIcon = decisionMeta?.icon || CheckCircle2
  const components = workspace?.components || []
  const completeCount = components.filter(m => m.status === 'COMPLETE' || m.status === 'APPROVED').length
  const totalCount = workspace?.actionable_total ?? components.filter(m => m.status !== 'PLANNED').length
  const plannedCount = workspace?.planned_count ?? components.filter(m => m.status === 'PLANNED').length
  const progressLabel = `${completeCount}/${totalCount} available components complete${plannedCount ? ` · ${plannedCount} planned` : ''}`
  const audienceDraftStale = generatedAudience
    ? isAudienceDocumentStale(generatedAudience, documents)
    : false
  const documentCards = generatedAudience
    ? [{
        id: `audience-${generatedAudience.target}`,
        document_type: generatedAudience.target,
        title: generatedAudience.title,
        status: audienceDraftStale ? 'STALE' : 'GENERATED',
        document_content: generatedAudience,
      }, ...documents]
    : documents

  const generateAudienceDraft = () => {
    try {
      const draft = generateAudienceDocument(documents, {
        target: audienceTarget,
        branding: brandingMode,
        brandName,
      })
      setGeneratedAudience(draft)
      setAudienceError('')
    } catch (generationError) {
      setAudienceError(generationError.message || 'Could not create this audience draft.')
    }
  }

  const downloadAudienceDraft = () => {
    if (!generatedAudience || audienceDraftStale) return
    const blob = new Blob([audienceDocumentMarkdown(generatedAudience)], { type: 'text/markdown;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `${generatedAudience.target.toLowerCase().replaceAll('_', '-')}.md`
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
  }

  const downloadAudienceServerExport = async (format) => {
    if (!generatedAudience || audienceDraftStale) return
    setServerExportError(null)
    setServerExportingFormat(format)
    try {
      const res = await downloadDeliverableExport({
        apiService,
        backendKey: `audience/${generatedAudience.target.toLowerCase()}`,
        format,
        queryParams: {
          branding: brandingMode,
          brand_name: brandName,
        },
      })
      if (!res.success && !res.stale) {
        setServerExportError(res.error || `Unable to export ${format.toUpperCase()}.`)
      }
    } catch {
      setServerExportError(`Unable to export ${format.toUpperCase()}.`)
    } finally {
      setServerExportingFormat(null)
    }
  }

  return (
    <div className="min-h-screen bg-background text-foreground">
      {/* Header */}
      <div className="bg-background border-b border-border">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-6 flex items-center gap-4">
          <Link to="/venture-profile" className="text-muted-foreground hover:text-foreground transition-colors">
            <ArrowLeft className="h-5 w-5" />
          </Link>
          <div className="flex-1">
            <p className="text-[11px] font-mono uppercase tracking-wider text-primary">VENTURE ENVIRONMENT</p>
            <h1 className="text-xl font-bold text-foreground">Venture Environment</h1>
            <p className="text-sm text-muted-foreground">
              Working workspace — {progressLabel}
            </p>
          </div>
          <button type="button" aria-label="Refresh venture environment" disabled={loading} onClick={load} className="cp-icon-button">
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>

        {/* Tab bar */}
        <div className="max-w-6xl mx-auto px-4 sm:px-6 flex gap-1 pb-0">
          {[
            ['workspace', 'Workspace'],
            ['environment', 'Phase 6 Detail'],
            ['documents', `Generated documents${documents.length ? ` (${documents.length})` : ''}`],
          ].map(([id, label]) => (
            <button
              key={id}
              onClick={() => setTab(id)}
              className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
                tab === id
                  ? 'border-primary text-primary'
                  : 'border-transparent text-muted-foreground hover:text-foreground'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8">

        {loading && (
          <div className="flex items-center justify-center py-20">
            <Loader2 className="h-6 w-6 animate-spin text-primary mr-3" />
            <span className="text-muted-foreground">Loading workspace…</span>
          </div>
        )}

        {!loading && error && (
          <div className="bg-red-500/10 border border-red-500/25 rounded-xl p-4 text-red-700 text-sm">{error}</div>
        )}

        {/* ── Workspace tab ─────────────────────────────────────────────── */}
        {!loading && !error && tab === 'workspace' && (
          <div className="space-y-6">
            {/* Onboarding banner — §6 context */}
            <div className="bg-amber-500/10 border border-amber-500/25 rounded-xl px-5 py-4 flex items-start gap-3">
              <AlertCircle className="h-5 w-5 text-amber-800 mt-0.5 flex-shrink-0" />
              <div>
                <p className="text-sm font-semibold text-amber-800">Venture Operating Environment — CEO §6</p>
                <p className="text-xs text-amber-800 mt-1 leading-relaxed">
                  "Can we build the necessary business components so the venture can actually function?"
                  Review available components to understand operational readiness. Generated documents are drafts for your review, not approvals or independently validated claims.
                </p>
              </div>
            </div>
            {/* Progress bar */}
            {workspace && (
              <div className="cp-telemetry-card rounded-xl px-5 py-4">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-sm font-semibold text-foreground">Venture Components</span>
                  <span className="text-xs text-muted-foreground">{progressLabel}</span>
                </div>
                <div className="w-full bg-muted rounded-full h-1.5">
                  <div
                    className="h-1.5 rounded-full bg-primary transition-all"
                    style={{ width: `${totalCount ? Math.round(completeCount / totalCount * 100) : 0}%` }}
                  />
                </div>
                {workspace.readiness_score != null && (
                  <p className="text-xs text-muted-foreground mt-2">Phase 6 readiness: {workspace.readiness_score}/100</p>
                )}
              </div>
            )}

            {/* Component grid — 2 columns on desktop, 1 on mobile */}
            {components.length > 0 ? (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4" data-testid="workspace-components">
                {components.map(mod => (
                  <ModuleCard key={mod.id} module={mod} onOpenDocuments={() => setTab('documents')} />
                ))}
              </div>
            ) : (
              <div className="bg-card border border-border rounded-xl p-10 text-center">
                <Building2 className="h-12 w-12 text-muted-foreground mx-auto mb-4" />
                <p className="text-foreground font-semibold mb-2">No workspace data yet</p>
                <p className="text-muted-foreground text-sm mb-6 max-w-md mx-auto">
                  Complete earlier phases to populate your venture workspace.
                </p>
                <Link to="/assessment">
                  <Button className="bg-primary hover:bg-primary text-foreground">
                    Go to Assessment <ArrowRight className="h-4 w-4 ml-2" />
                  </Button>
                </Link>
              </div>
            )}
          </div>
        )}

        {/* ── Phase 6 Detail tab ────────────────────────────────────────── */}
        {!loading && !error && tab === 'environment' && (
          <div className="space-y-6">
            {!env ? (
              <div className="bg-card border border-border rounded-xl p-10 text-center">
                <Building2 className="h-12 w-12 text-muted-foreground mx-auto mb-4" />
                <p className="text-foreground font-semibold mb-2 text-lg">Phase 6 not yet completed</p>
                <p className="text-muted-foreground text-sm mb-6 max-w-md mx-auto">
                  Complete Phase 6 (Business Development) to generate your Personalized Venture Environment.
                </p>
                <Link to="/assessment">
                  <Button className="bg-primary hover:bg-primary text-foreground">
                    Go to Assessment <ArrowRight className="h-4 w-4 ml-2" />
                  </Button>
                </Link>
              </div>
            ) : (
              <>
                {decisionMeta && (
                  <div className={`rounded-xl border px-5 py-4 flex items-start gap-4 ${decisionMeta.bg}`}>
                    <DecisionIcon className={`h-5 w-5 mt-0.5 flex-shrink-0 ${decisionMeta.color}`} />
                    <div className="flex-1">
                      <p className={`font-semibold ${decisionMeta.color}`}>{decisionMeta.label}</p>
                      <p className="text-sm text-foreground mt-1">{env.decision_rationale}</p>
                    </div>
                  </div>
                )}

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="bg-card border border-border rounded-xl px-5 py-4">
                    <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-2">Readiness Score</p>
                    <div className="flex items-end gap-2 mb-3">
                      <span className="text-4xl font-bold text-foreground">{env.readiness_score || 0}</span>
                      <span className="text-muted-foreground text-sm mb-1">/100</span>
                    </div>
                    <div className="w-full bg-card rounded-full h-2">
                      <div
                        className="h-2 rounded-full bg-primary transition-all"
                        style={{ width: `${env.readiness_score || 0}%` }}
                      />
                    </div>
                  </div>

                  <div className="bg-card border border-border rounded-xl px-5 py-4">
                    <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-2">
                      Blockers ({(env.blockers || []).length})
                    </p>
                    {(env.blockers || []).length === 0 ? (
                      <div className="flex items-center gap-2 text-emerald-700">
                        <BadgeCheck className="h-4 w-4" />
                        <span className="text-sm">No blockers — all clear</span>
                      </div>
                    ) : (
                      <ul className="space-y-1">
                        {env.blockers.map((b, i) => (
                          <li key={i} className="flex items-start gap-2 text-sm text-red-700">
                            <AlertCircle className="h-3.5 w-3.5 mt-0.5 flex-shrink-0 text-red-700" />
                            {b}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>

                {env.venture_summary  && <SectionCard icon={Target}    title="Venture Summary"  fields={env.venture_summary} />}
                {env.financial_model  && <SectionCard icon={DollarSign} title="Financial Model"  fields={env.financial_model} />}
                {env.go_to_market     && <SectionCard icon={MapPin}     title="Go-to-Market"     fields={env.go_to_market} />}
                {env.operations       && <SectionCard icon={Building2}  title="Operations"       fields={env.operations} />}
                {env.risk_register    && <SectionCard icon={ShieldAlert} title="Risk Register"   fields={env.risk_register} />}
              </>
            )}
          </div>
        )}

        {!loading && !error && tab === 'documents' && (
          <div className="space-y-5" data-testid="phase6-generated-documents">
            <div className="bg-sky-500/10 border border-sky-500/25 rounded-xl px-5 py-4">
              <p className="text-sm font-semibold text-sky-700">Drafts built from your venture inputs</p>
              <p className="text-xs text-muted-foreground mt-1">Review and correct these source-linked documents before relying on or sharing them.</p>
            </div>
            {documents.length > 0 && (
              <section className="cp-telemetry-card rounded-xl p-5 space-y-4" data-testid="audience-document-builder">
                <div>
                  <h2 className="text-base font-semibold text-foreground">Create an audience-ready draft</h2>
                  <p className="text-xs text-muted-foreground mt-1">Reorganizes saved venture inputs for a reader. It does not invent evidence, funder requirements, or financial forecasts.</p>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <label className="text-xs text-muted-foreground space-y-1.5">
                    <span>Document audience</span>
                    <select value={audienceTarget} onChange={event => setAudienceTarget(event.target.value)} className="w-full rounded-lg bg-card border border-border px-3 py-2 text-sm text-foreground">
                      {AUDIENCE_DOCUMENT_TARGETS.map(target => <option key={target.value} value={target.value}>{target.label}</option>)}
                    </select>
                  </label>
                  <label className="text-xs text-muted-foreground space-y-1.5">
                    <span>Branding</span>
                    <select value={brandingMode} onChange={event => setBrandingMode(event.target.value)} className="w-full rounded-lg bg-card border border-border px-3 py-2 text-sm text-foreground">
                      <option value="NO_BRANDING">No branding</option>
                      <option value="CO_BRANDED">Co-branded</option>
                      <option value="WHITE_LABEL">White-label</option>
                    </select>
                  </label>
                  {brandingMode !== 'NO_BRANDING' && (
                    <label className="md:col-span-2 text-xs text-muted-foreground space-y-1.5">
                      <span>{brandingMode === 'CO_BRANDED' ? 'Partner or co-brand name' : 'Client or recipient name'} (optional)</span>
                      <input value={brandName} maxLength={120} onChange={event => setBrandName(event.target.value)} className="w-full rounded-lg bg-card border border-border px-3 py-2 text-sm text-foreground" placeholder="Enter a display name" />
                    </label>
                  )}
                </div>
                <div className="flex flex-wrap items-center gap-3">
                  <Button type="button" onClick={generateAudienceDraft} className="bg-primary hover:bg-primary/90 text-primary-foreground">Create draft <ArrowRight className="h-4 w-4 ml-2" /></Button>
                  {generatedAudience && (
                    <>
                      <Button
                        type="button"
                        onClick={() => downloadAudienceServerExport('pdf')}
                        disabled={audienceDraftStale || Boolean(serverExportingFormat)}
                        className="bg-primary hover:bg-primary/90 text-primary-foreground disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        {serverExportingFormat === 'pdf' ? <Loader2 className="h-4 w-4 mr-2 animate-spin" /> : <Download className="h-4 w-4 mr-2" />}
                        Download PDF
                      </Button>
                      <Button
                        type="button"
                        onClick={() => downloadAudienceServerExport('html')}
                        disabled={audienceDraftStale || Boolean(serverExportingFormat)}
                        variant="outline"
                        className="border-border text-foreground disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        {serverExportingFormat === 'html' ? <Loader2 className="h-4 w-4 mr-2 animate-spin" /> : <Download className="h-4 w-4 mr-2" />}
                        Download HTML
                      </Button>
                      <Button type="button" onClick={downloadAudienceDraft} disabled={audienceDraftStale} variant="outline" className="border-border text-foreground disabled:cursor-not-allowed disabled:opacity-50"><Download className="h-4 w-4 mr-2" />Download Markdown</Button>
                      {audienceDraftStale && <p role="status" className="text-xs text-amber-800">Source documents changed or are no longer available. Create a fresh draft before downloading.</p>}
                      {serverExportError && <p role="alert" className="text-xs text-rose-700">{serverExportError}</p>}
                    </>
                  )}
                  {audienceError && <p role="alert" className="text-xs text-amber-800">{audienceError}</p>}
                </div>
              </section>
            )}
            {documents.length === 0 ? (
              <div className="cp-telemetry-card rounded-xl p-10 text-center">
                <FileText className="h-10 w-10 text-muted-foreground mx-auto mb-4" />
                <p className="text-foreground font-semibold mb-2">No generated documents yet</p>
                <p className="text-muted-foreground text-sm mb-6">Save your Phase 6 answers and submit the assessment to create these drafts.</p>
                <Link to="/assessment"><Button className="bg-primary hover:bg-primary/90 text-primary-foreground">Continue Phase 6 <ArrowRight className="h-4 w-4 ml-2" /></Button></Link>
              </div>
            ) : documentCards.map(document => {
              const content = document.document_content || {}
              const stale = document.status === 'STALE'
              return (
                <article key={document.id} className="cp-telemetry-card rounded-xl overflow-hidden" data-testid={`generated-document-${document.document_type}`}>
                  <div className="px-5 py-4 border-b border-border flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <h2 className="text-base font-semibold text-foreground">{document.title}</h2>
                      <p className="text-xs text-muted-foreground mt-1">Draft for founder review · {content.generated_at ? new Date(content.generated_at).toLocaleString() : 'Generation date unavailable'}</p>
                    </div>
                    <span className={`text-[10px] font-bold uppercase px-2 py-1 rounded border ${stale ? STATUS_STYLE.STALE.bg + ' ' + STATUS_STYLE.STALE.color : STATUS_STYLE.DRAFT.bg + ' ' + STATUS_STYLE.DRAFT.color}`}>
                      {stale ? 'Needs refresh' : 'Draft'}
                    </span>
                  </div>
                  <div className="p-5 space-y-5">
                    {content.purpose && (
                      <div className="rounded-lg bg-primary/5 border border-primary/20 p-3 space-y-1">
                        {content.brand_label && <p className="text-xs font-semibold text-primary">{content.brand_label}</p>}
                        <p className="text-sm text-foreground">{content.purpose}</p>
                      </div>
                    )}
                    {stale && <p className="text-sm text-amber-800 bg-amber-500/10 border border-amber-500/20 rounded-lg p-3">Source inputs changed after this draft was generated. Submit Phase 6 again to create an updated version.</p>}
                    {document.document_type === 'PITCH_DECK' ? (
                      <PitchDeckViewer document={document} />
                    ) : (content.sections || []).map(section => (
                      <section key={section.key}>
                        <div className="flex items-center justify-between gap-3 mb-2">
                          <h3 className="text-sm font-semibold text-foreground">{section.title}</h3>
                          {section.completeness && <span className="text-[10px] uppercase tracking-wide text-muted-foreground">{section.completeness.toLowerCase().replaceAll('_', ' ')}</span>}
                        </div>
                        {section.items ? (
                          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                            {section.items.map(item => (
                              <div key={item.label} className="cp-telemetry-subcard rounded-lg p-3">
                                <p className="text-[10px] font-semibold text-muted-foreground uppercase tracking-wide">{item.label}</p>
                                <p className="text-sm text-foreground whitespace-pre-wrap mt-1">{item.value == null || item.value === '' ? 'Not provided' : typeof item.value === 'string' ? item.value : JSON.stringify(item.value)}</p>
                                <p className="text-[10px] text-muted-foreground mt-2">Source: {item.source}</p>
                              </div>
                            ))}
                          </div>
                        ) : section.projection ? (
                          <pre className="cp-telemetry-subcard text-xs text-foreground whitespace-pre-wrap break-words rounded-lg p-3">{JSON.stringify(section.projection, null, 2)}</pre>
                        ) : null}
                      </section>
                    ))}
                    {(content.warnings || []).map((warning, index) => <p key={index} className="text-xs text-amber-800 bg-amber-500/10 rounded-lg p-3">{warning}</p>)}
                  </div>
                </article>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}
