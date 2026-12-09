import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ArrowLeft, FilePlus2, Loader2, ShieldCheck } from 'lucide-react'
import { Link } from 'react-router'
import apiService from '../services/api.js'
import { useI18n } from '../contexts/I18nContext.jsx'
import RunwayBurndownChart from '../components/venture/RunwayBurndownChart.jsx'

const KINDS = ['COST', 'REVENUE', 'RUNWAY', 'BUDGET', 'FUNDING_NEED', 'SPENDING_LIMIT', 'CASH_OBSERVATION']
const BASES = ['ACTUAL', 'OBSERVED', 'FORECAST', 'BUDGET', 'TARGET']

const SCOPE_BOUNDARY_COPY = {
  en: {
    title: 'Pre-Launch Scope Boundary — Day-1 Handover to 019-FAB',
    body: 'This ledger records pre-launch cash observations, runway, and Day-1 opening budgets up to launch readiness. Ongoing post-launch daily bookkeeping, BTW/VAT return filings, payroll, and operational invoicing are out of scope here and belong in 019-FAB.',
    linkLabel: 'Open Day-1 Handover Bundle (019-FAB)',
    blockedError: 'Ongoing post-launch daily bookkeeping, VAT/BTW return filing, payroll, and operational invoicing belong in 019-FAB rather than this pre-launch ledger. Export your 0-credit Day-1 Handover Bundle from Post-Journey Cockpit.',
  },
  nl: {
    title: 'Pre-Launch Afbakening — Dag-1 Overdracht naar 019-FAB',
    body: 'Dit grootboek registreert alleen pre-launch kasobservaties, runway en Dag-1 startbudgetten tot lanceergereedheid. Doorlopende dagelijkse boekhouding, btw-aangiftes, loonadministratie en operationele facturatie horen thuis in 019-FAB.',
    linkLabel: 'Open Dag-1 Overdrachtspakket (019-FAB)',
    blockedError: 'Doorlopende dagelijkse boekhouding, btw-aangifte, loonadministratie en operationele facturatie horen thuis in 019-FAB. Exporteer je 0-credit Dag-1 Overdrachtspakket via Post-Journey Cockpit.',
  },
}

const POST_LAUNCH_SCOPE_REGEX = /\b(vat[-_\s]+returns?|vat[-_\s]+filings?|btw[-_\s]?aangiftes?|daily[-_\s]+bookkeeping|post[-_\s]+launch[-_\s]+bookkeeping|dag(?:elijkse)?\s*boekhouding|payroll|loonadministratie|salarisadministratie|operational[-_\s]+invoicing|operational[-_\s]+invoices?|issue[-_\s]+invoices?|verkoopfactu(?:ur|ren)|facturatie|bank[-_\s]+reconciliation|bankmutaties|general[-_\s]+ledger|grootboek|journaalposten|accounts[-_\s]+payable|accounts[-_\s]+receivable)\b/i

function detectPostLaunchOperationalScope(label, note) {
  return POST_LAUNCH_SCOPE_REGEX.test(`${label || ''} ${note || ''}`)
}

function localToday() {
  const now = new Date()
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10)
}

const initialForm = () => ({
  record_kind: 'COST', record_basis: 'ACTUAL', amount: '', currency: 'EUR',
  period_start: localToday(), period_end: '',
  source_label: '', source_note: '', venture_id: '', supersedes_record_id: '',
})

export default function FinancialRecordsPage() {
  const { formatDate, locale, t } = useI18n()
  const boundaryCopy = locale === 'nl' ? SCOPE_BOUNDARY_COPY.nl : SCOPE_BOUNDARY_COPY.en
  const [records, setRecords] = useState([])
  const [hasMore, setHasMore] = useState(false)
  const [ventures, setVentures] = useState([])
  const [filter, setFilter] = useState('')
  const [form, setForm] = useState(initialForm)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [enablementRunway, setEnablementRunway] = useState(null)
  const loadSequence = useRef(0)

  const load = useCallback(async (page = 1, append = false) => {
    const sequence = ++loadSequence.current
    setLoading(true)
    setError('')
    if (!append) setRecords([])
    const params = new URLSearchParams({ page: String(page), per_page: '100' })
    if (filter) params.set('venture_id', filter)
    const [ledger, history, health] = await Promise.all([
      apiService.get(`/v1/vos/financial-records?${params}`),
      page === 1 ? apiService.get('/v1/phase2/history?per_page=100') : Promise.resolve(null),
      page === 1 ? apiService.get('/v1/ventures/enablement-health').catch(() => null) : Promise.resolve(null),
    ])
    if (sequence !== loadSequence.current) return
    if (ledger.success) {
      const nextRecords = ledger.data?.financial_records || []
      setRecords(current => append ? [...current, ...nextRecords] : nextRecords)
      setHasMore(Boolean(ledger.data?.has_next))
    }
    else setError(ledger.error || t('finance.error.load'))
    if (history?.success) setVentures(history.data?.versions || [])
    if (health?.success) {
      const nextRunway = health.data?.enablement_health?.runway ?? health.data?.runway ?? null
      setEnablementRunway(nextRunway)
    }
    setLoading(false)
  }, [filter, t])

  useEffect(() => { load() }, [load])

  const correctedIds = useMemo(() => new Set(records.map(row => row.supersedes_record_id).filter(Boolean)), [records])
  const correctionCandidates = records.filter(row => !correctedIds.has(row.id))
  const isRunway = form.record_kind === 'RUNWAY'
  const isCorrection = Boolean(form.supersedes_record_id)
  const actuals = records.filter(row => ['ACTUAL', 'OBSERVED'].includes(row.record_basis))
  const plans = records.filter(row => ['FORECAST', 'BUDGET', 'TARGET'].includes(row.record_basis))
  const activeActuals = actuals.filter(row => !correctedIds.has(row.id))
  const latestCash = activeActuals.find(row => row.record_kind === 'CASH_OBSERVATION')
  const latestCost = activeActuals.find(row => row.record_kind === 'COST')
  const latestRevenue = activeActuals.find(row => row.record_kind === 'REVENUE')

  function update(field, value) {
    setForm(current => ({ ...current, [field]: value }))
  }

  function chooseCorrection(value) {
    const prior = records.find(row => String(row.id) === value)
    if (!prior) {
      setForm(current => ({ ...current, supersedes_record_id: '' }))
      return
    }
    setForm(current => ({
      ...current,
      supersedes_record_id: String(prior.id),
      record_kind: prior.record_kind,
      record_basis: prior.record_basis,
      currency: prior.currency || 'EUR',
      venture_id: prior.venture_id == null ? '' : String(prior.venture_id),
      period_start: prior.period_start || current.period_start,
      period_end: prior.period_end || '',
    }))
  }

  async function submit(event) {
    event.preventDefault()
    if (saving) return
    setError('')
    setNotice('')
    if (detectPostLaunchOperationalScope(form.source_label, form.source_note)) {
      setError(boundaryCopy.blockedError)
      return
    }
    setSaving(true)
    const payload = {
      record_kind: form.record_kind,
      record_basis: form.record_basis,
      amount: form.amount,
      currency: isRunway ? null : form.currency.trim().toUpperCase(),
      unit: isRunway ? 'MONTHS' : null,
      period_start: form.period_start,
      period_end: form.period_end || null,
      source_label: form.source_label.trim(),
      source_note: form.source_note.trim() || null,
      venture_id: form.venture_id === '' ? null : Number(form.venture_id),
      supersedes_record_id: form.supersedes_record_id ? Number(form.supersedes_record_id) : null,
    }
    const result = await apiService.post('/v1/vos/financial-records', payload)
    if (!result.success) {
      setError(result.error || t('finance.error.save'))
      setSaving(false)
      return
    }
    setNotice(t('finance.saved'))
    setForm(initialForm())
    setSaving(false)
    await load()
  }

  return <div className="min-h-screen bg-background px-4 pb-12 pt-8 text-foreground sm:px-6">
    <div className="mx-auto max-w-6xl space-y-6">
      <Link to="/venture-profile" className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground"><ArrowLeft aria-hidden="true" className="h-4 w-4" />{t('finance.back')}</Link>
      <header className="cp-telemetry-card rounded-2xl border border-emerald-500/25 p-6">
        <div className="flex items-start gap-3"><ShieldCheck aria-hidden="true" className="mt-1 h-6 w-6 shrink-0 text-emerald-700" /><div>
          <h1 className="text-2xl font-semibold text-foreground">{t('finance.title')}</h1>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-muted-foreground">{t('finance.description')}</p>
          <p className="mt-3 rounded-lg border border-border bg-muted/60 p-3 text-xs leading-5 text-muted-foreground">{t('finance.provenanceNotice')}</p>
          <div data-testid="fab-boundary-notice" className="mt-3 rounded-lg border border-amber-500/30 bg-amber-500/5 p-3 text-xs leading-5 text-foreground">
            <p className="font-semibold text-amber-800">{boundaryCopy.title}</p>
            <p className="mt-1 text-muted-foreground">{boundaryCopy.body}</p>
            <Link to="/post-journey" className="mt-1.5 inline-flex items-center font-semibold text-primary hover:underline">
              {boundaryCopy.linkLabel} →
            </Link>
          </div>
        </div></div>
        {(latestCash || latestCost || latestRevenue) && (
          <div className="mt-4 grid grid-cols-1 sm:grid-cols-3 gap-3">
            {[
              { id: 'cash', label: t('finance.kind.CASH_OBSERVATION'), row: latestCash, accent: '#10b981' },
              { id: 'cost', label: t('finance.kind.COST'), row: latestCost, accent: '#f59e0b' },
              { id: 'rev', label: t('finance.kind.REVENUE'), row: latestRevenue, accent: '#38bdf8' },
            ].map(item => (
              <div key={item.id} className="cp-telemetry-subcard cp-kpi-tile rounded-xl p-3">
                <div className="cp-kpi-accent" style={{ backgroundColor: item.accent }} />
                <p className="text-[11px] font-mono uppercase tracking-wider text-muted-foreground">{item.label}</p>
                <p className="mt-1 text-base font-bold text-foreground">
                  {item.row ? formatAmount(item.row, t) : '—'}
                </p>
                <p className="mt-0.5 text-[11px] text-muted-foreground truncate">
                  {item.row ? item.row.source_label : '—'}
                </p>
              </div>
            ))}
          </div>
        )}
      </header>
      {error && <p role="alert" className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-700">{error}</p>}
      {notice && <p role="status" className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm text-emerald-700">{notice}</p>}
      {enablementRunway?.effective_months != null && (
        <RunwayBurndownChart runway={enablementRunway} />
      )}
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.1fr)_minmax(340px,0.9fr)]">
        <section className="cp-telemetry-card space-y-4 rounded-2xl p-5 sm:p-6">
          <div className="flex flex-wrap items-end justify-between gap-3"><div><h2 className="text-lg font-semibold text-foreground">{t('finance.ledgerTitle')}</h2><p className="mt-1 text-xs text-muted-foreground">{t('finance.ledgerDescription')}</p></div>
            <label className="block w-full sm:w-56 space-y-1 text-xs"><span className="block text-muted-foreground">{t('finance.filterVenture')}</span><select value={filter} onChange={event => setFilter(event.target.value)} className="w-full rounded-lg border border-border bg-card px-3 py-2.5 text-foreground"><option value="">{t('finance.allVentures')}</option><option value="unassigned">{t('finance.unassigned')}</option>{ventures.map(item => <option key={item.id} value={item.id}>{t('finance.ventureVersion', { version: item.version, status: item.status || '' })}</option>)}</select></label>
          </div>
          {loading && records.length === 0 ? <p role="status" className="flex items-center gap-2 text-sm text-muted-foreground"><Loader2 className="h-4 w-4 animate-spin" />{t('finance.loading')}</p> : records.length === 0 ? <p className="rounded-lg border border-border bg-muted/50 p-4 text-sm text-muted-foreground">{t('finance.empty')}</p> : <div className="space-y-5">
            <RecordGroup title={t('finance.actuals')} note={t('finance.actualsNote')} rows={actuals} formatDate={formatDate} t={t} />
            <RecordGroup title={t('finance.plans')} note={t('finance.plansNote')} rows={plans} formatDate={formatDate} t={t} />
            {hasMore && <button type="button" disabled={loading} onClick={() => load(Math.floor(records.length / 100) + 1, true)} className="w-full rounded-lg border border-border px-4 py-2 text-sm text-primary hover:bg-muted/50 disabled:opacity-50">{loading ? t('finance.loading') : t('finance.loadMore')}</button>}
          </div>}
        </section>
        <section className="cp-telemetry-card rounded-2xl p-5 sm:p-6">
          <div className="mb-5 flex items-center gap-2"><FilePlus2 aria-hidden="true" className="h-5 w-5 text-primary" /><h2 className="text-lg font-semibold text-foreground">{isCorrection ? t('finance.correctionTitle') : t('finance.addTitle')}</h2></div>
          <form onSubmit={submit} className="space-y-4">
            <label className="block space-y-1 text-sm"><span className="text-muted-foreground">{t('finance.corrects')}</span><select value={form.supersedes_record_id} onChange={event => chooseCorrection(event.target.value)} className="w-full rounded-lg border border-border bg-card px-3 py-2.5 text-foreground"><option value="">{t('finance.notCorrection')}</option>{correctionCandidates.map(row => <option key={row.id} value={row.id}>#{row.id} · {t(`finance.kind.${row.record_kind}`)} · {formatAmount(row, t)}</option>)}</select></label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block space-y-1 text-sm"><span className="text-muted-foreground">{t('finance.kindLabel')}</span><select required disabled={isCorrection} value={form.record_kind} onChange={event => update('record_kind', event.target.value)} className="w-full rounded-lg border border-border bg-card px-3 py-2.5 text-foreground disabled:opacity-70">{KINDS.map(value => <option key={value} value={value}>{t(`finance.kind.${value}`)}</option>)}</select></label>
              <label className="block space-y-1 text-sm"><span className="text-muted-foreground">{t('finance.basisLabel')}</span><select required disabled={isCorrection} value={form.record_basis} onChange={event => update('record_basis', event.target.value)} className="w-full rounded-lg border border-border bg-card px-3 py-2.5 text-foreground disabled:opacity-70">{BASES.map(value => <option key={value} value={value}>{t(`finance.basis.${value}`)}</option>)}</select></label>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block space-y-1 text-sm"><span className="text-muted-foreground">{t('finance.amount')} {isRunway ? t('finance.monthsUnit') : ''}</span><input required type="number" min="0" max="999999999999.99" step="0.01" inputMode="decimal" value={form.amount} onChange={event => update('amount', event.target.value)} className="w-full rounded-lg border border-border bg-card px-3 py-2.5 text-foreground" /></label>
              {isRunway ? <p className="self-end pb-3 text-xs text-muted-foreground">{t('finance.runwayNote')}</p> : <label className="block space-y-1 text-sm"><span className="text-muted-foreground">{t('finance.currency')}</span><input required maxLength={3} pattern="[A-Za-z]{3}" value={form.currency} onChange={event => update('currency', event.target.value)} placeholder="EUR" className="w-full rounded-lg border border-border bg-card px-3 py-2.5 uppercase text-foreground" /></label>}
            </div>
            <label className="block space-y-1 text-sm"><span className="text-muted-foreground">{t('finance.venture')}</span><select value={form.venture_id} onChange={event => update('venture_id', event.target.value)} disabled={isCorrection} className="w-full rounded-lg border border-border bg-card px-3 py-2.5 text-foreground disabled:opacity-70"><option value="">{t('finance.unassigned')}</option>{ventures.map(item => <option key={item.id} value={item.id}>{t('finance.ventureVersion', { version: item.version, status: item.status || '' })}</option>)}</select></label>
            <div className="grid gap-3 sm:grid-cols-2"><DateInput label={t('finance.periodStart')} value={form.period_start} onChange={value => update('period_start', value)} required /><DateInput label={t('finance.periodEnd')} value={form.period_end} onChange={value => update('period_end', value)} /></div>
            <label className="block space-y-1 text-sm"><span className="text-muted-foreground">{t('finance.sourceLabel')}</span><input required maxLength={120} value={form.source_label} onChange={event => update('source_label', event.target.value)} placeholder={t('finance.sourcePlaceholder')} className="w-full rounded-lg border border-border bg-card px-3 py-2.5 text-foreground placeholder:text-muted-foreground" /></label>
            <label className="block space-y-1 text-sm"><span className="text-muted-foreground">{t('finance.sourceNote')}</span><textarea maxLength={1000} rows={3} value={form.source_note} onChange={event => update('source_note', event.target.value)} className="w-full resize-y rounded-lg border border-border bg-card px-3 py-2.5 text-foreground" /></label>
            <button type="submit" disabled={saving || loading} className="w-full rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground hover:bg-primary/90 disabled:opacity-50">{saving ? t('finance.saving') : t('finance.save')}</button>
          </form>
        </section>
      </div>
    </div>
  </div>
}

function DateInput({ label, value, onChange, required = false }) {
  return <label className="block space-y-1 text-sm"><span className="text-muted-foreground">{label}</span><input type="date" required={required} value={value} onChange={event => onChange(event.target.value)} className="w-full rounded-lg border border-border bg-card px-3 py-2.5 text-foreground" /></label>
}

function RecordGroup({ title, note, rows, formatDate, t }) {
  if (!rows.length) return null
  return <section aria-label={title}><h3 className="text-sm font-semibold text-primary">{title}</h3><p className="mb-2 mt-1 text-xs text-muted-foreground">{note}</p><ol className="space-y-2">{rows.map(row => <li key={row.id} className="cp-telemetry-subcard rounded-xl p-3">
    <div className="flex flex-wrap items-start justify-between gap-2"><div><p className="text-sm font-medium text-foreground">{t(`finance.kind.${row.record_kind}`)} <span className="text-xs text-muted-foreground">· {t(`finance.basis.${row.record_basis}`)}</span></p><p className="mt-1 text-xs text-muted-foreground">{formatDate(row.period_start, { dateStyle: 'medium' })}{row.period_end ? ` – ${formatDate(row.period_end, { dateStyle: 'medium' })}` : ''}</p></div><strong className="whitespace-nowrap text-sm text-foreground">{formatAmount(row, t)}</strong></div>
    <p className="mt-2 text-xs text-muted-foreground">{t('finance.source')}: {row.source_label}{row.source_note ? ` · ${row.source_note}` : ''}</p>
    {row.supersedes_record_id && <p className="mt-1 text-xs text-amber-700">{t('finance.correctsRecord', { id: row.supersedes_record_id })}</p>}
  </li>)}</ol></section>
}

function formatAmount(row, t) {
  return row.unit === 'MONTHS' ? `${row.amount} ${t('finance.monthsUnit')}` : `${row.currency} ${row.amount}`
}
