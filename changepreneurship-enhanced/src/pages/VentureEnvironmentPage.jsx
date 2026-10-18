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
} from 'lucide-react'
import { Button } from '@/components/ui/button.jsx'
import apiService from '@/services/api.js'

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
  COMPLETE:   { label: 'Complete',  color: 'text-emerald-700', bg: 'bg-emerald-500/10 border-emerald-500/20', dot: 'bg-success' },
  PARTIAL:    { label: 'Partial',   color: 'text-amber-800',  bg: 'bg-yellow-500/10  border-yellow-500/20',  dot: 'bg-yellow-400'  },
  DRAFT:      { label: 'Draft',     color: 'text-sky-400',     bg: 'bg-sky-500/10     border-sky-500/20',     dot: 'bg-sky-400'     },
  APPROVED:   { label: 'Approved',  color: 'text-emerald-700', bg: 'bg-emerald-500/10 border-emerald-500/20', dot: 'bg-success' },
  MISSING:    { label: 'Missing',   color: 'text-muted-foreground',   bg: 'bg-muted/8    border-border',   dot: 'bg-muted'   },
  BLOCKED:    { label: 'Blocked',   color: 'text-red-700',     bg: 'bg-red-500/10     border-red-500/20',     dot: 'bg-destructive'     },
}

// ── Decision display config ───────────────────────────────────────────────────
const DECISION_META = {
  PROCEED_TO_PROTOTYPE:    { label: 'Ready to Prototype',      color: 'text-emerald-700', bg: 'bg-emerald-500/10 border-emerald-500/20', icon: Rocket    },
  REVISE_COMPONENTS:       { label: 'Revise Components',       color: 'text-amber-800',  bg: 'bg-yellow-500/10  border-yellow-500/20',  icon: Wrench    },
  SEEK_PROFESSIONAL_SUPPORT:{ label: 'Seek Professional Support', color: 'text-primary', bg: 'bg-primary/10 border-primary/20', icon: ShieldAlert },
  PAUSE_AND_VALIDATE:      { label: 'Pause & Validate',        color: 'text-red-700',     bg: 'bg-red-500/10     border-red-500/20',     icon: AlertCircle },
}

// ── Component module card ─────────────────────────────────────────────────────
function ModuleCard({ module }) {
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
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [tab, setTab] = useState('workspace') // 'workspace' | 'environment'

  const load = async () => {
    setLoading(true); setError(null)
    try {
      const [workspaceRes, envRes] = await Promise.all([
        apiService.request('/v1/venture-environment/workspace'),
        apiService.request('/v1/phase6/environment'),
      ])
      if (workspaceRes.success) setWorkspace(workspaceRes.data)
      if (envRes.success && envRes.data?.environment) setEnv(envRes.data.environment)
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
  const totalCount = workspace?.total || 12

  return (
    <div className="min-h-screen bg-background text-foreground">
      {/* Header */}
      <div className="bg-background border-b border-primary/20">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-6 flex items-center gap-4">
          <Link to="/venture-profile" className="text-muted-foreground hover:text-foreground transition-colors">
            <ArrowLeft className="h-5 w-5" />
          </Link>
          <div className="flex-1">
            <h1 className="text-xl font-bold text-foreground">Venture Environment</h1>
            <p className="text-sm text-muted-foreground">
              Working workspace — {completeCount}/{totalCount} modules complete
            </p>
          </div>
          <button type="button" aria-label="Refresh venture environment" disabled={loading} onClick={load} className="cp-icon-button">
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>

        {/* Tab bar */}
        <div className="max-w-6xl mx-auto px-4 sm:px-6 flex gap-1 pb-0">
          {[['workspace', 'Workspace'], ['environment', 'Phase 6 Detail']].map(([id, label]) => (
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
                  Complete these 12 modules to validate your venture's operational readiness before launch.
                </p>
              </div>
            </div>
            {/* Progress bar */}
            {workspace && (
              <div className="bg-muted border border-border rounded-xl px-5 py-4">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-sm font-semibold text-foreground">Venture Components</span>
                  <span className="text-xs text-muted-foreground">{completeCount}/{totalCount} modules complete</span>
                </div>
                <div className="w-full bg-muted rounded-full h-1.5">
                  <div
                    className="h-1.5 rounded-full bg-primary transition-all"
                    style={{ width: `${Math.round(completeCount / totalCount * 100)}%` }}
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
                  <ModuleCard key={mod.id} module={mod} />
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
      </div>
    </div>
  )
}
