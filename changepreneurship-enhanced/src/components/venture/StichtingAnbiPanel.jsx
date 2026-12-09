import React, { useCallback, useEffect, useState } from 'react'
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  Download,
  FileText,
  Landmark,
  Loader2,
  RefreshCw,
  Scale,
  ShieldCheck,
  Sparkles,
  Users,
} from 'lucide-react'
import apiService from '../../services/api'
import { useI18n } from '../../contexts/I18nContext.jsx'

const DEFAULT_BOARD_MEMBERS = [
  { role: 'voorzitter', name: '', independent: true, is_family_related: false, receives_salary: false },
  { role: 'secretaris', name: '', independent: true, is_family_related: false, receives_salary: false },
  { role: 'penningmeester', name: '', independent: true, is_family_related: false, receives_salary: false },
]

export default function StichtingAnbiPanel({
  legalForm = 'stichting_anbi',
  onLegalFormChange,
  sectionFilter = 'all',
  compact = false,
  ventureName = '',
  formState: controlledFormState,
  onFormStateChange,
  budgetForm: controlledBudgetForm,
  onBudgetFormChange,
  exportState: controlledExportState,
  onExportStateChange,
}) {
  const { locale } = useI18n()
  const isNl = locale === 'nl'

  const [internalFormState, setInternalFormState] = useState({
    legal_form: legalForm === 'stichting' ? 'stichting' : 'stichting_anbi',
    board_members: DEFAULT_BOARD_MEMBERS,
    single_person_majority_control: false,
    uitkeringsverbod_confirmed: true,
    has_liquidation_anbi_clause: true,
    has_beleidsplan: true,
    has_publication_url: false,
    integrity_declaration_confirmed: true,
    publication_url: '',
    rsin: '',
  })

  const [internalBudgetForm, setInternalBudgetForm] = useState({
    municipal_subsidy_eur: 25000,
    oranje_fonds_eur: 15000,
    vsbfonds_eur: 10000,
    rvo_grant_eur: 0,
    philanthropic_grants_eur: 5000,
    private_donations_eur: 5000,
    algemeen_nut_program_eur: 55000,
    fundraising_cost_eur: 2500,
    governance_overhead_eur: 2500,
    cash_reserve_eur: 12000,
    target_beneficiaries_count: 250,
    estimated_social_value_eur: 150000,
  })

  const [internalExportState, setInternalExportState] = useState({
    branding: 'NO_BRANDING',
    brandName: '',
    beleidsplanDoc: null,
    beleidsplanMarkdown: '',
  })

  const formState = controlledFormState ?? internalFormState
  const setFormState = onFormStateChange ?? setInternalFormState
  const budgetForm = controlledBudgetForm ?? internalBudgetForm
  const setBudgetForm = onBudgetFormChange ?? setInternalBudgetForm
  const exportState = controlledExportState ?? internalExportState
  const setExportState = onExportStateChange ?? setInternalExportState

  const { branding, brandName, beleidsplanDoc, beleidsplanMarkdown } = exportState
  const setBranding = (val) => setExportState((prev) => ({ ...prev, branding: val }))
  const setBrandName = (val) => setExportState((prev) => ({ ...prev, brandName: val }))
  const setBeleidsplanDoc = (val) => setExportState((prev) => ({ ...prev, beleidsplanDoc: val }))
  const setBeleidsplanMarkdown = (val) => setExportState((prev) => ({ ...prev, beleidsplanMarkdown: val }))

  const [anbiResult, setAnbiResult] = useState(null)
  const [budgetResult, setBudgetResult] = useState(null)
  const [loadingCheck, setLoadingCheck] = useState(false)
  const [loadingBudget, setLoadingBudget] = useState(false)
  const [exportingFormat, setExportingFormat] = useState(null)
  const [statusMessage, setStatusMessage] = useState('')
  const [errorMessage, setErrorMessage] = useState('')

  useEffect(() => {
    if (legalForm === 'stichting' || legalForm === 'stichting_anbi') {
      setFormState((prev) => (
        prev.legal_form === legalForm ? prev : { ...prev, legal_form: legalForm }
      ))
    }
  }, [legalForm, setFormState])

  const totalBudgetEur =
    Number(budgetForm.algemeen_nut_program_eur || 0) +
    Number(budgetForm.fundraising_cost_eur || 0) +
    Number(budgetForm.governance_overhead_eur || 0)

  const runAnbiCheck = useCallback(async (persist = false) => {
    setLoadingCheck(true)
    setErrorMessage('')
    try {
      const res = await apiService.post('/v1/venture/stichting/anbi-check', {
        legal_form: formState.legal_form,
        seeking_anbi: formState.legal_form === 'stichting_anbi',
        algemeen_nut_spend_eur: Number(budgetForm.algemeen_nut_program_eur || 0),
        total_spend_eur: totalBudgetEur,
        board_members: formState.board_members,
        has_voorzitter: formState.board_members.some((m) => m.role === 'voorzitter' && Boolean(m.name?.trim())),
        has_secretaris: formState.board_members.some((m) => m.role === 'secretaris' && Boolean(m.name?.trim())),
        has_penningmeester: formState.board_members.some((m) => m.role === 'penningmeester' && Boolean(m.name?.trim())),
        single_person_majority_control: formState.single_person_majority_control,
        uitkeringsverbod_confirmed: formState.uitkeringsverbod_confirmed,
        has_liquidation_anbi_clause: formState.has_liquidation_anbi_clause,
        has_beleidsplan: formState.has_beleidsplan,
        has_publication_url: formState.has_publication_url || Boolean(formState.publication_url.trim()),
        integrity_declaration_confirmed: formState.integrity_declaration_confirmed,
        persist_track: persist,
      })
      const payload = res?.data ?? res
      if (res?.success === false) {
        setErrorMessage(res.error || (isNl ? 'ANBI-controle mislukt' : 'ANBI check failed'))
      } else if (payload?.checks) {
        setAnbiResult(payload)
      }
    } catch {
      setErrorMessage(isNl ? 'Kon ANBI-status niet controleren.' : 'Could not run ANBI compliance check.')
    } finally {
      setLoadingCheck(false)
    }
  }, [
    budgetForm.algemeen_nut_program_eur,
    formState.board_members,
    formState.has_beleidsplan,
    formState.has_liquidation_anbi_clause,
    formState.has_publication_url,
    formState.integrity_declaration_confirmed,
    formState.legal_form,
    formState.publication_url,
    formState.single_person_majority_control,
    formState.uitkeringsverbod_confirmed,
    isNl,
    totalBudgetEur,
  ])

  const runSubsidyBudget = useCallback(async () => {
    setLoadingBudget(true)
    setErrorMessage('')
    try {
      const res = await apiService.post('/v1/venture/stichting/subsidy-budget', budgetForm)
      const payload = res?.data ?? res
      if (res?.success === false) {
        setErrorMessage(res.error || (isNl ? 'Subsidiebegroting mislukt' : 'Subsidy budget calculation failed'))
      } else if (payload?.funding_summary) {
        setBudgetResult(payload)
      }
    } catch {
      setErrorMessage(isNl ? 'Kon subsidiebegroting niet berekenen.' : 'Could not calculate subsidy budget.')
    } finally {
      setLoadingBudget(false)
    }
  }, [budgetForm, isNl])

  useEffect(() => {
    runAnbiCheck(false)
  }, [runAnbiCheck])

  useEffect(() => {
    runSubsidyBudget()
  }, [runSubsidyBudget])

  const updateBoardMember = (role, field, value) => {
    setFormState((prev) => ({
      ...prev,
      board_members: prev.board_members.map((m) =>
        m.role === role ? { ...m, [field]: value } : m
      ),
    }))
  }

  const handleExportBeleidsplan = async (format = 'json') => {
    setExportingFormat(format)
    setErrorMessage('')
    setStatusMessage('')
    try {
      const bodyPayload = {
        format: 'json',
        branding,
        brand_name: brandName,
        venture_name: ventureName || undefined,
        legal_form: formState.legal_form,
        board_members: formState.board_members,
        algemeen_nut_share_percent:
          budgetResult?.funding_summary?.algemeen_nut_share_percent ??
          anbiResult?.algemeen_nut_share_percent ??
          92,
        has_liquidation_anbi_clause: formState.has_liquidation_anbi_clause,
        integrity_declaration_confirmed: formState.integrity_declaration_confirmed,
        publication_url: formState.publication_url,
        rsin: formState.rsin,
        ...budgetForm,
      }

      if (format === 'json' || format === 'markdown') {
        const res = await apiService.post('/v1/venture/stichting/beleidsplan-export', bodyPayload)
        const data = res?.data ?? res
        if (res?.success === false) {
          setErrorMessage(res.error || (isNl ? 'Beleidsplan export mislukt' : 'Beleidsplan export failed'))
          return
        }
        setBeleidsplanDoc(data.document || null)
        setBeleidsplanMarkdown(data.markdown || '')
        if (format === 'markdown' && data.markdown && typeof window !== 'undefined') {
          const blob = new Blob([data.markdown], { type: 'text/markdown;charset=utf-8' })
          const url = URL.createObjectURL(blob)
          const link = document.createElement('a')
          link.href = url
          link.download = `stichting_anbi_beleidsplan_${branding.toLowerCase()}.md`
          document.body.appendChild(link)
          link.click()
          link.remove()
          URL.revokeObjectURL(url)
        }
        setStatusMessage(
          isNl ? 'ANBI-beleidsplan bijgewerkt (0 credits).' : 'ANBI Beleidsplan generated (0 credits).'
        )
        return
      }

      const rawResponse = await fetch(`${apiService.getApiBaseUrl()}/v1/venture/stichting/beleidsplan-export`, {
        method: 'POST',
        credentials: 'include',
        headers: apiService.getHeaders(),
        body: JSON.stringify({ ...bodyPayload, format }),
      })
      if (!rawResponse.ok) {
        const errPayload = await rawResponse.json().catch(() => ({}))
        setErrorMessage(errPayload?.error || (isNl ? 'Download mislukt' : 'Download failed'))
        return
      }
      const blob = await rawResponse.blob()
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `stichting_anbi_beleidsplan_${branding.toLowerCase()}.${format}`
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
      setStatusMessage(
        isNl ? `Beleidsplan (${format.toUpperCase()}) gedownload.` : `Beleidsplan (${format.toUpperCase()}) downloaded.`
      )
    } catch {
      setErrorMessage(isNl ? 'Kon beleidsplan niet exporteren.' : 'Could not export ANBI Beleidsplan.')
    } finally {
      setExportingFormat(null)
    }
  }

  const showGovernance = sectionFilter === 'all' || sectionFilter === 'governance'
  const showBudget = sectionFilter === 'all' || sectionFilter === 'budget'
  const showBeleidsplan = sectionFilter === 'all' || sectionFilter === 'beleidsplan'

  const funding = budgetResult?.funding_summary
  const sroi = budgetResult?.sroi_scorecard
  const sharePct = funding?.algemeen_nut_share_percent ?? anbiResult?.algemeen_nut_share_percent ?? 0
  const isAnbi90Met = sharePct >= 90

  return (
    <div className="space-y-6" data-testid="stichting-anbi-panel">
      {/* Scope & Non-Profit Track Header */}
      <div className="rounded-2xl border border-teal-500/30 bg-teal-500/[0.04] p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="rounded-xl bg-teal-500/15 p-2 text-teal-700">
              <Landmark className="h-5 w-5" />
            </div>
            <div>
              <span className="text-[11px] font-bold uppercase tracking-wider text-teal-700">
                {isNl ? 'Nederlandse Stichting & ANBI Track (0 Credits)' : 'Dutch Stichting & ANBI Track (0 Credits)'}
              </span>
              <h2 className="text-base font-bold text-foreground">
                {isNl
                  ? 'Bestuur, >= 90% Algemeen Nut, Subsidiebegroting & ANBI Beleidsplan'
                  : 'Board Governance, >= 90% Public Benefit, Subsidy Budget & ANBI Beleidsplan'}
              </h2>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <select
              aria-label={isNl ? 'Stichting rechtsvorm' : 'Stichting legal form'}
              value={formState.legal_form}
              onChange={(e) => {
                const next = e.target.value
                setFormState((prev) => ({ ...prev, legal_form: next }))
                onLegalFormChange?.(next)
              }}
              className="rounded-lg border border-border bg-card px-3 py-1.5 text-xs font-semibold text-foreground"
            >
              <option value="stichting_anbi">Stichting + ANBI (Art. 5b AWR)</option>
              <option value="stichting">Stichting (Art. 2:285 BW / SBBI)</option>
            </select>
            {anbiResult && (
              <span
                className={`rounded-full px-3 py-1 text-xs font-bold border ${
                  anbiResult.readiness_status === 'ANBI_READY'
                    ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-700'
                    : anbiResult.readiness_status === 'SBBI_ELIGIBLE'
                    ? 'bg-sky-500/10 border-sky-500/30 text-sky-700'
                    : 'bg-amber-500/10 border-amber-500/30 text-amber-800'
                }`}
              >
                {anbiResult.readiness_status} · {anbiResult.compliance_score}%
              </span>
            )}
          </div>
        </div>

        <p className="text-xs text-muted-foreground leading-relaxed">
          {isNl
            ? 'Een stichting heeft geen aandeelhouders, geeft geen aandelen/vesting uit en kent een wettelijk winstuitkeringsverbod (Art. 2:285 lid 3 BW). Pre-launch voorbereiding stopt vóór doorlopende dagelijkse boekhouding, btw-aangifte en facturatie (019-FAB).'
            : 'A Dutch stichting has no shareholders, issues no equity/vesting, and prohibits profit distributions (Art. 2:285(3) BW). Pre-launch scope stops cleanly before ongoing daily bookkeeping, VAT filings, and operational invoicing (019-FAB).'}
        </p>

        {errorMessage && (
          <p role="alert" className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-700">
            {errorMessage}
          </p>
        )}
        {statusMessage && (
          <p className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-700">
            {statusMessage}
          </p>
        )}
      </div>

      {/* Section A: 3-Role Bestuur Governance & ANBI Compliance Checks */}
      {showGovernance && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="rounded-2xl border border-border bg-card p-5 space-y-4 shadow-sm">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-foreground flex items-center gap-2">
                <Users className="h-4 w-4 text-teal-700" />
                {isNl ? 'Driekoppig Bestuur & Statuten (Art. 2:285 BW)' : '3-Role Bestuur & Statutory Clauses'}
              </h3>
              <button
                type="button"
                onClick={() => runAnbiCheck(true)}
                disabled={loadingCheck}
                className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-600 disabled:opacity-50"
              >
                {loadingCheck ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
                {isNl ? 'ANBI Check Opslaan' : 'Verify & Save ANBI'}
              </button>
            </div>

            <div className="space-y-2.5 text-xs">
              {formState.board_members.map((member) => {
                const roleLabel =
                  member.role === 'voorzitter'
                    ? (isNl ? 'Voorzitter (Chair)' : 'Voorzitter (Chair)')
                    : member.role === 'secretaris'
                    ? (isNl ? 'Secretaris (Secretary)' : 'Secretaris (Secretary)')
                    : (isNl ? 'Penningmeester (Treasurer)' : 'Penningmeester (Treasurer)')
                return (
                  <div key={member.role} className="rounded-xl border border-border bg-muted/20 p-3 space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-foreground">{roleLabel}</span>
                      <label className="flex items-center gap-1.5 text-[11px] text-muted-foreground cursor-pointer">
                        <input
                          type="checkbox"
                          checked={member.receives_salary}
                          onChange={(e) => updateBoardMember(member.role, 'receives_salary', e.target.checked)}
                          className="rounded border-border accent-teal-600"
                        />
                        {isNl ? 'Ontvangt salaris (blokkeert ANBI)' : 'Receives board salary (blocks ANBI)'}
                      </label>
                    </div>
                    <input
                      type="text"
                      value={member.name}
                      onChange={(e) => updateBoardMember(member.role, 'name', e.target.value)}
                      placeholder={isNl ? `Naam ${member.role}...` : `${member.role} full name...`}
                      className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground"
                    />
                  </div>
                )
              })}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-2 border-t border-border text-xs">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={formState.uitkeringsverbod_confirmed}
                  onChange={(e) => setFormState((prev) => ({ ...prev, uitkeringsverbod_confirmed: e.target.checked }))}
                  className="rounded border-border accent-teal-600"
                />
                <span>{isNl ? 'Winstuitkeringsverbod (Art. 2:285 lid 3 BW)' : 'Zero-dividend clause (Art. 2:285 BW)'}</span>
              </label>

              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={formState.has_liquidation_anbi_clause}
                  onChange={(e) => setFormState((prev) => ({ ...prev, has_liquidation_anbi_clause: e.target.checked }))}
                  className="rounded border-border accent-teal-600"
                />
                <span>{isNl ? 'Liquidatiesaldo naar ANBI' : 'Liquidation surplus to ANBI'}</span>
              </label>

              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={!formState.single_person_majority_control}
                  onChange={(e) => setFormState((prev) => ({ ...prev, single_person_majority_control: !e.target.checked }))}
                  className="rounded border-border accent-teal-600"
                />
                <span>{isNl ? 'Geen meerderheidszeggenschap één persoon' : 'Independent control (no single majority)'}</span>
              </label>

              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={formState.integrity_declaration_confirmed}
                  onChange={(e) => setFormState((prev) => ({ ...prev, integrity_declaration_confirmed: e.target.checked }))}
                  className="rounded border-border accent-teal-600"
                />
                <span>{isNl ? 'Integriteitsverklaring bestuur' : 'Board integrity declaration'}</span>
              </label>
            </div>
          </div>

          <div className="rounded-2xl border border-border bg-card p-5 space-y-3 shadow-sm">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-foreground flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-teal-700" />
                {isNl ? 'Wettelijke ANBI & Notaris Controles' : 'Statutory ANBI & Notary Checks'}
              </h3>
              <span
                className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold border ${
                  isAnbi90Met
                    ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-700'
                    : 'bg-rose-500/10 border-rose-500/30 text-rose-700'
                }`}
              >
                {`${sharePct}% / >= 90% Algemeen Nut`}
              </span>
            </div>

            <div className="space-y-2 max-h-[360px] overflow-y-auto pr-1">
              {(anbiResult?.checks || []).map((check) => (
                <div
                  key={check.id}
                  className={`rounded-xl border p-2.5 text-xs ${
                    check.passed
                      ? 'border-emerald-500/25 bg-emerald-500/[0.04]'
                      : 'border-amber-500/30 bg-amber-500/[0.06]'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-1.5 font-semibold text-foreground">
                      {check.passed ? (
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-700 shrink-0" />
                      ) : (
                        <AlertTriangle className="h-3.5 w-3.5 text-amber-700 shrink-0" />
                      )}
                      <span>{isNl ? check.title_nl : check.title}</span>
                    </div>
                    <span className="text-[10px] font-mono text-muted-foreground shrink-0">{check.citation}</span>
                  </div>
                  <p className="mt-1 text-[11px] text-muted-foreground">{check.passed ? check.detail : check.remediation}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Section B: Subsidy Pipeline, >= 90% Algemeen Nut Allocator & SROI Scorecard */}
      {showBudget && (
        <div className="rounded-2xl border border-border bg-card p-5 space-y-5 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-sm font-bold text-foreground flex items-center gap-2">
                <Scale className="h-4 w-4 text-teal-700" />
                {isNl
                  ? 'Subsidie-, Fondsenbegroting & SROI Impact Scorecard (Vervangt Equity/MRR)'
                  : 'Subsidy Pipeline, >= 90% Algemeen Nut Budget & SROI Impact Scorecard'}
              </h3>
              <p className="text-xs text-muted-foreground mt-0.5">
                {isNl
                  ? 'Plan Gemeente-, Oranje Fonds-, VSBfonds-, RVO-subsidies en giften, en bewaak de >= 90% bestedingsnorm.'
                  : 'Model Municipal, Oranje Fonds, VSBfonds, RVO grants and donations while enforcing the >= 90% public-benefit rule.'}
              </p>
            </div>
            <button
              type="button"
              onClick={runSubsidyBudget}
              disabled={loadingBudget}
              className="inline-flex items-center gap-1.5 rounded-lg border border-teal-500/30 bg-teal-500/10 px-3 py-1.5 text-xs font-semibold text-teal-700 hover:bg-teal-500/20 disabled:opacity-50"
            >
              {loadingBudget ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
              {isNl ? 'Herbereken Begroting' : 'Recalculate Budget'}
            </button>
          </div>

          {!compact && (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
              <div className="rounded-xl border border-border bg-muted/20 p-3.5 space-y-2.5">
                <p className="font-bold text-foreground">{isNl ? 'Subsidies & Giften (€/jaar)' : 'Subsidies & Donations (€/yr)'}</p>
                {[
                  ['municipal_subsidy_eur', isNl ? 'Gemeente subsidie' : 'Municipal subsidy'],
                  ['oranje_fonds_eur', 'Oranje Fonds'],
                  ['vsbfonds_eur', 'VSBfonds'],
                  ['rvo_grant_eur', 'RVO / EU Grant'],
                  ['philanthropic_grants_eur', isNl ? 'Vermogensfondsen' : 'Philanthropic funds'],
                  ['private_donations_eur', isNl ? 'Particuliere giften' : 'Private donations'],
                ].map(([key, label]) => (
                  <label key={key} className="flex items-center justify-between gap-2">
                    <span className="text-muted-foreground">{label}</span>
                    <input
                      type="number"
                      min="0"
                      step="500"
                      value={budgetForm[key]}
                      onChange={(e) => setBudgetForm((prev) => ({ ...prev, [key]: Number(e.target.value || 0) }))}
                      className="w-28 rounded border border-border bg-background px-2 py-1 text-right font-mono text-foreground"
                    />
                  </label>
                ))}
              </div>

              <div className="rounded-xl border border-border bg-muted/20 p-3.5 space-y-2.5">
                <p className="font-bold text-foreground">{isNl ? 'Bestedingsverdeling (€/jaar)' : 'Spend Allocation (€/yr)'}</p>
                {[
                  ['algemeen_nut_program_eur', isNl ? 'Algemeen nut programma' : 'Algemeen nut program'],
                  ['fundraising_cost_eur', isNl ? 'Wervingskosten' : 'Fundraising cost'],
                  ['governance_overhead_eur', isNl ? 'Bestuur & beheer' : 'Governance & admin'],
                  ['cash_reserve_eur', isNl ? 'Startreserve (kas)' : 'Starting cash reserve'],
                ].map(([key, label]) => (
                  <label key={key} className="flex items-center justify-between gap-2">
                    <span className="text-muted-foreground">{label}</span>
                    <input
                      type="number"
                      min="0"
                      step="500"
                      value={budgetForm[key]}
                      onChange={(e) => setBudgetForm((prev) => ({ ...prev, [key]: Number(e.target.value || 0) }))}
                      className="w-28 rounded border border-border bg-background px-2 py-1 text-right font-mono text-foreground"
                    />
                  </label>
                ))}
              </div>

              <div className="rounded-xl border border-border bg-muted/20 p-3.5 space-y-2.5">
                <p className="font-bold text-foreground">{isNl ? 'Maatschappelijke Impact (SROI)' : 'Social Impact & SROI'}</p>
                <label className="flex items-center justify-between gap-2">
                  <span className="text-muted-foreground">{isNl ? 'Doelgroep bereik (aantal)' : 'Target beneficiaries'}</span>
                  <input
                    type="number"
                    min="0"
                    step="10"
                    value={budgetForm.target_beneficiaries_count}
                    onChange={(e) => setBudgetForm((prev) => ({ ...prev, target_beneficiaries_count: Number(e.target.value || 0) }))}
                    className="w-28 rounded border border-border bg-background px-2 py-1 text-right font-mono text-foreground"
                  />
                </label>
                <label className="flex items-center justify-between gap-2">
                  <span className="text-muted-foreground">{isNl ? 'Geschatte SROI-waarde (€)' : 'Est. social value (€)'}</span>
                  <input
                    type="number"
                    min="0"
                    step="1000"
                    value={budgetForm.estimated_social_value_eur}
                    onChange={(e) => setBudgetForm((prev) => ({ ...prev, estimated_social_value_eur: Number(e.target.value || 0) }))}
                    className="w-28 rounded border border-border bg-background px-2 py-1 text-right font-mono text-foreground"
                  />
                </label>
                {sroi?.impact_kpis && (
                  <ul className="pt-2 border-t border-border space-y-1 text-[11px] text-muted-foreground">
                    {sroi.impact_kpis.map((kpi, idx) => (
                      <li key={idx}>
                        <strong className="text-foreground">{kpi.metric}:</strong> {kpi.target}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          )}

          {funding && (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
              <div className="rounded-xl border border-teal-500/30 bg-teal-500/[0.04] p-3">
                <span className="text-[10px] font-semibold uppercase text-muted-foreground">
                  {isNl ? 'Algemeen Nut %' : 'Algemeen Nut Share'}
                </span>
                <div className={`text-xl font-extrabold mt-0.5 ${funding.anbi_90_percent_compliant ? 'text-emerald-700' : 'text-rose-700'}`}>
                  {funding.algemeen_nut_share_percent}%
                </div>
                <span className="text-[10px] font-bold text-muted-foreground">
                  {funding.anbi_90_percent_compliant ? 'ANBI >= 90% OK' : 'BELOW 90%'}
                </span>
              </div>

              <div className="rounded-xl border border-border bg-muted/20 p-3">
                <span className="text-[10px] font-semibold uppercase text-muted-foreground">
                  {isNl ? 'Subsidiepijplijn' : 'Funding Pipeline'}
                </span>
                <div className="text-xl font-extrabold text-foreground mt-0.5">
                  €{Number(funding.total_funding_eur).toLocaleString()}
                </div>
                <span className="text-[10px] text-muted-foreground">
                  {isNl ? `Budget: €${Number(funding.total_budget_eur).toLocaleString()}` : `Budget: €${Number(funding.total_budget_eur).toLocaleString()}`}
                </span>
              </div>

              <div className="rounded-xl border border-border bg-muted/20 p-3">
                <span className="text-[10px] font-semibold uppercase text-muted-foreground">
                  {isNl ? 'Kosten / Begunstigde' : 'Cost / Beneficiary'}
                </span>
                <div className="text-xl font-extrabold text-foreground mt-0.5">
                  {sroi?.cost_per_beneficiary_eur != null ? `€${sroi.cost_per_beneficiary_eur}` : '—'}
                </div>
                <span className="text-[10px] text-muted-foreground">
                  {sroi?.target_beneficiaries_count || 0} {isNl ? 'bereikt' : 'reached'}
                </span>
              </div>

              <div className="rounded-xl border border-border bg-muted/20 p-3">
                <span className="text-[10px] font-semibold uppercase text-muted-foreground">
                  {isNl ? 'SROI Ratio' : 'SROI Ratio'}
                </span>
                <div className="text-xl font-extrabold text-teal-700 mt-0.5">
                  {sroi?.sroi_ratio != null ? `${sroi.sroi_ratio}:1` : '—'}
                </div>
                <span className="text-[10px] text-muted-foreground">{funding.runway_status}</span>
              </div>
            </div>
          )}

          {budgetResult?.warnings?.length > 0 && (
            <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 space-y-1 text-xs text-amber-800">
              {budgetResult.warnings.map((w, idx) => (
                <p key={idx} className="flex items-center gap-1.5">
                  <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                  <span>{w}</span>
                </p>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Section C: ANBI Beleidsplan Export */}
      {showBeleidsplan && (
        <div className="rounded-2xl border border-border bg-card p-5 space-y-4 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-sm font-bold text-foreground flex items-center gap-2">
                <FileText className="h-4 w-4 text-teal-700" />
                {isNl ? 'ANBI Beleidsplan & Publicatie Export' : 'ANBI Beleidsplan & Transparency Export'}
              </h3>
              <p className="text-xs text-muted-foreground mt-0.5">
                {isNl
                  ? 'Genereer een wettelijk onderbouwd actueel beleidsplan (Art. 1a Uitv.reg. AWR) voor Belastingdienst, gemeenten en fondsen.'
                  : 'Generate a statutory multi-year policy plan (actueel beleidsplan) for Belastingdienst ANBI filing, municipalities, and funds.'}
              </p>
            </div>
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/10 border border-emerald-500/25 px-2.5 py-0.5 text-[11px] font-bold text-emerald-700">
              <Building2 className="h-3 w-3" />
              019-FAB Pre-Launch Scope
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            <div>
              <label className="font-semibold text-muted-foreground block mb-1">RSIN (KvK / Belastingdienst)</label>
              <input
                type="text"
                value={formState.rsin}
                onChange={(e) => setFormState((prev) => ({ ...prev, rsin: e.target.value }))}
                placeholder="e.g. 861234567"
                className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-foreground"
              />
            </div>
            <div>
              <label className="font-semibold text-muted-foreground block mb-1">
                {isNl ? 'ANBI Publicatie-URL' : 'ANBI Public URL'}
              </label>
              <input
                type="url"
                value={formState.publication_url}
                onChange={(e) =>
                  setFormState((prev) => ({
                    ...prev,
                    publication_url: e.target.value,
                    has_publication_url: Boolean(e.target.value.trim()),
                  }))
                }
                placeholder="https://stichting.nl/anbi"
                className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-foreground"
              />
            </div>
            <div>
              <label className="font-semibold text-muted-foreground block mb-1">Branding</label>
              <select
                value={branding}
                onChange={(e) => setBranding(e.target.value)}
                className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-foreground"
              >
                <option value="NO_BRANDING">Standard (Platform)</option>
                <option value="CO_BRANDED">Co-Branded</option>
                <option value="WHITE_LABEL">White-Label</option>
              </select>
            </div>
            <div>
              <label className="font-semibold text-muted-foreground block mb-1">
                {isNl ? 'Partner / Fondsnaam' : 'Partner / Funder Name'}
              </label>
              <input
                type="text"
                value={brandName}
                onChange={(e) => setBrandName(e.target.value)}
                placeholder="e.g. Oranje Fonds"
                disabled={branding === 'NO_BRANDING'}
                className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-foreground disabled:opacity-50"
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => handleExportBeleidsplan('json')}
              disabled={Boolean(exportingFormat)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-600 disabled:opacity-50"
            >
              {exportingFormat === 'json' ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
              {isNl ? 'Preview Beleidsplan' : 'Preview Beleidsplan'}
            </button>
            <button
              type="button"
              onClick={() => handleExportBeleidsplan('html')}
              disabled={Boolean(exportingFormat)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-card px-3 py-1.5 text-xs font-semibold text-foreground hover:bg-muted disabled:opacity-50"
            >
              <Download className="h-3.5 w-3.5" />
              HTML
            </button>
            <button
              type="button"
              onClick={() => handleExportBeleidsplan('markdown')}
              disabled={Boolean(exportingFormat)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-card px-3 py-1.5 text-xs font-semibold text-foreground hover:bg-muted disabled:opacity-50"
            >
              <Download className="h-3.5 w-3.5" />
              Markdown
            </button>
            <button
              type="button"
              onClick={() => handleExportBeleidsplan('pdf')}
              disabled={Boolean(exportingFormat)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-card px-3 py-1.5 text-xs font-semibold text-foreground hover:bg-muted disabled:opacity-50"
            >
              <Download className="h-3.5 w-3.5" />
              PDF
            </button>
          </div>

          {beleidsplanDoc && (
            <div className="rounded-xl border border-border bg-muted/20 p-4 space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <strong className="text-foreground">{beleidsplanDoc.title}</strong>
                <span className="text-[10px] font-mono text-muted-foreground">
                  {beleidsplanDoc.sections?.length || 0} sections
                </span>
              </div>
              {beleidsplanMarkdown && (
                <pre className="max-h-56 overflow-y-auto whitespace-pre-wrap rounded-lg border border-border bg-background p-3 font-mono text-[11px] text-foreground">
                  {beleidsplanMarkdown}
                </pre>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
