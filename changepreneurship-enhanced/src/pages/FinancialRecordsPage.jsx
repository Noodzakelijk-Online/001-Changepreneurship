import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ArrowLeft, FilePlus2, Loader2, ShieldCheck } from 'lucide-react'
import { Link } from 'react-router'
import apiService from '../services/api.js'
import { useI18n } from '../contexts/I18nContext.jsx'

const KINDS = ['COST', 'REVENUE', 'RUNWAY', 'BUDGET', 'FUNDING_NEED', 'SPENDING_LIMIT', 'CASH_OBSERVATION']
const BASES = ['ACTUAL', 'OBSERVED', 'FORECAST', 'BUDGET', 'TARGET']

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
  const { formatDate, t } = useI18n()
  const [records, setRecords] = useState([])
  const [hasMore, setHasMore] = useState(false)
  const [ventures, setVentures] = useState([])
  const [filter, setFilter] = useState('')
  const [form, setForm] = useState(initialForm)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const loadSequence = useRef(0)

  const load = useCallback(async (page = 1, append = false) => {
    const sequence = ++loadSequence.current
    setLoading(true)
    setError('')
    if (!append) setRecords([])
    const params = new URLSearchParams({ page: String(page), per_page: '100' })
    if (filter) params.set('venture_id', filter)
    const [ledger, history] = await Promise.all([
      apiService.get(`/v1/vos/financial-records?${params}`),
      page === 1 ? apiService.get('/v1/phase2/history?per_page=100') : Promise.resolve(null),
    ])
    if (sequence !== loadSequence.current) return
    if (ledger.success) {
      const nextRecords = ledger.data?.financial_records || []
      setRecords(current => append ? [...current, ...nextRecords] : nextRecords)
      setHasMore(Boolean(ledger.data?.has_next))
    }
    else setError(ledger.error || t('finance.error.load'))
    if (history?.success) setVentures(history.data?.versions || [])
    setLoading(false)
  }, [filter, t])

  useEffect(() => { load() }, [load])

  const correctedIds = useMemo(() => new Set(records.map(row => row.supersedes_record_id).filter(Boolean)), [records])
  const correctionCandidates = records.filter(row => !correctedIds.has(row.id))
  const isRunway = form.record_kind === 'RUNWAY'
  const isCorrection = Boolean(form.supersedes_record_id)
  const actuals = records.filter(row => ['ACTUAL', 'OBSERVED'].includes(row.record_basis))
  const plans = records.filter(row => ['FORECAST', 'BUDGET', 'TARGET'].includes(row.record_basis))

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
    setSaving(true)
    setError('')
    setNotice('')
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

  return <main className="min-h-screen bg-[#0a0a0f] px-4 pb-12 pt-8 text-white sm:px-6">
    <div className="mx-auto max-w-6xl space-y-6">
      <Link to="/venture-profile" className="inline-flex items-center gap-2 text-sm text-slate-400 hover:text-white"><ArrowLeft aria-hidden="true" className="h-4 w-4" />{t('finance.back')}</Link>
      <header className="rounded-2xl border border-emerald-400/20 bg-gradient-to-br from-emerald-500/10 to-cyan-500/5 p-6">
        <div className="flex items-start gap-3"><ShieldCheck aria-hidden="true" className="mt-1 h-6 w-6 shrink-0 text-emerald-300" /><div>
          <h1 className="text-2xl font-semibold">{t('finance.title')}</h1>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-300">{t('finance.description')}</p>
          <p className="mt-3 rounded-lg bg-black/20 p-3 text-xs leading-5 text-slate-400">{t('finance.provenanceNotice')}</p>
        </div></div>
      </header>
      {error && <p role="alert" className="rounded-lg border border-red-400/30 bg-red-500/10 p-3 text-sm text-red-200">{error}</p>}
      {notice && <p role="status" className="rounded-lg border border-emerald-400/30 bg-emerald-500/10 p-3 text-sm text-emerald-200">{notice}</p>}
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.1fr)_minmax(340px,0.9fr)]">
        <section className="space-y-4 rounded-2xl border border-white/10 bg-white/[0.03] p-5 sm:p-6">
          <div className="flex flex-wrap items-end justify-between gap-3"><div><h2 className="text-lg font-semibold">{t('finance.ledgerTitle')}</h2><p className="mt-1 text-xs text-slate-400">{t('finance.ledgerDescription')}</p></div>
            <label className="text-xs text-slate-300">{t('finance.filterVenture')}<select value={filter} onChange={event => setFilter(event.target.value)} className="mt-1 block rounded-lg border border-white/10 bg-[#11121a] px-3 py-2 text-sm text-white"><option value="">{t('finance.allVentures')}</option><option value="unassigned">{t('finance.unassigned')}</option>{ventures.map(item => <option key={item.id} value={item.id}>{t('finance.ventureVersion', { version: item.version, status: item.status || '' })}</option>)}</select></label>
          </div>
          {loading && records.length === 0 ? <p role="status" className="flex items-center gap-2 text-sm text-slate-400"><Loader2 className="h-4 w-4 animate-spin" />{t('finance.loading')}</p> : records.length === 0 ? <p className="rounded-lg bg-white/5 p-4 text-sm text-slate-400">{t('finance.empty')}</p> : <div className="space-y-5">
            <RecordGroup title={t('finance.actuals')} note={t('finance.actualsNote')} rows={actuals} formatDate={formatDate} t={t} />
            <RecordGroup title={t('finance.plans')} note={t('finance.plansNote')} rows={plans} formatDate={formatDate} t={t} />
            {hasMore && <button type="button" disabled={loading} onClick={() => load(Math.floor(records.length / 100) + 1, true)} className="w-full rounded-lg border border-white/10 px-4 py-2 text-sm text-cyan-200 disabled:opacity-50">{loading ? t('finance.loading') : t('finance.loadMore')}</button>}
          </div>}
        </section>
        <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5 sm:p-6">
          <div className="mb-5 flex items-center gap-2"><FilePlus2 aria-hidden="true" className="h-5 w-5 text-cyan-300" /><h2 className="text-lg font-semibold">{isCorrection ? t('finance.correctionTitle') : t('finance.addTitle')}</h2></div>
          <form onSubmit={submit} className="space-y-4">
            <label className="block space-y-1 text-sm"><span className="text-slate-300">{t('finance.corrects')}</span><select value={form.supersedes_record_id} onChange={event => chooseCorrection(event.target.value)} className="w-full rounded-lg border border-white/10 bg-[#11121a] px-3 py-2.5 text-white"><option value="">{t('finance.notCorrection')}</option>{correctionCandidates.map(row => <option key={row.id} value={row.id}>#{row.id} · {t(`finance.kind.${row.record_kind}`)} · {formatAmount(row, t)}</option>)}</select></label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block space-y-1 text-sm"><span className="text-slate-300">{t('finance.kindLabel')}</span><select required disabled={isCorrection} value={form.record_kind} onChange={event => update('record_kind', event.target.value)} className="w-full rounded-lg border border-white/10 bg-[#11121a] px-3 py-2.5 text-white disabled:opacity-70">{KINDS.map(value => <option key={value} value={value}>{t(`finance.kind.${value}`)}</option>)}</select></label>
              <label className="block space-y-1 text-sm"><span className="text-slate-300">{t('finance.basisLabel')}</span><select required disabled={isCorrection} value={form.record_basis} onChange={event => update('record_basis', event.target.value)} className="w-full rounded-lg border border-white/10 bg-[#11121a] px-3 py-2.5 text-white disabled:opacity-70">{BASES.map(value => <option key={value} value={value}>{t(`finance.basis.${value}`)}</option>)}</select></label>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block space-y-1 text-sm"><span className="text-slate-300">{t('finance.amount')} {isRunway ? t('finance.monthsUnit') : ''}</span><input required type="number" min="0" max="999999999999.99" step="0.01" inputMode="decimal" value={form.amount} onChange={event => update('amount', event.target.value)} className="w-full rounded-lg border border-white/10 bg-[#11121a] px-3 py-2.5 text-white" /></label>
              {isRunway ? <p className="self-end pb-3 text-xs text-slate-400">{t('finance.runwayNote')}</p> : <label className="block space-y-1 text-sm"><span className="text-slate-300">{t('finance.currency')}</span><input required maxLength={3} pattern="[A-Za-z]{3}" value={form.currency} onChange={event => update('currency', event.target.value)} placeholder="EUR" className="w-full rounded-lg border border-white/10 bg-[#11121a] px-3 py-2.5 uppercase text-white" /></label>}
            </div>
            <label className="block space-y-1 text-sm"><span className="text-slate-300">{t('finance.venture')}</span><select value={form.venture_id} onChange={event => update('venture_id', event.target.value)} disabled={isCorrection} className="w-full rounded-lg border border-white/10 bg-[#11121a] px-3 py-2.5 text-white disabled:opacity-70"><option value="">{t('finance.unassigned')}</option>{ventures.map(item => <option key={item.id} value={item.id}>{t('finance.ventureVersion', { version: item.version, status: item.status || '' })}</option>)}</select></label>
            <div className="grid gap-3 sm:grid-cols-2"><DateInput label={t('finance.periodStart')} value={form.period_start} onChange={value => update('period_start', value)} required /><DateInput label={t('finance.periodEnd')} value={form.period_end} onChange={value => update('period_end', value)} /></div>
            <label className="block space-y-1 text-sm"><span className="text-slate-300">{t('finance.sourceLabel')}</span><input required maxLength={120} value={form.source_label} onChange={event => update('source_label', event.target.value)} placeholder={t('finance.sourcePlaceholder')} className="w-full rounded-lg border border-white/10 bg-[#11121a] px-3 py-2.5 text-white placeholder:text-slate-600" /></label>
            <label className="block space-y-1 text-sm"><span className="text-slate-300">{t('finance.sourceNote')}</span><textarea maxLength={1000} rows={3} value={form.source_note} onChange={event => update('source_note', event.target.value)} className="w-full resize-y rounded-lg border border-white/10 bg-[#11121a] px-3 py-2.5 text-white" /></label>
            <button type="submit" disabled={saving || loading} className="w-full rounded-lg bg-indigo-500 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-400 disabled:opacity-50">{saving ? t('finance.saving') : t('finance.save')}</button>
          </form>
        </section>
      </div>
    </div>
  </main>
}

function DateInput({ label, value, onChange, required = false }) {
  return <label className="block space-y-1 text-sm"><span className="text-slate-300">{label}</span><input type="date" required={required} value={value} onChange={event => onChange(event.target.value)} className="w-full rounded-lg border border-white/10 bg-[#11121a] px-3 py-2.5 text-white" /></label>
}

function RecordGroup({ title, note, rows, formatDate, t }) {
  if (!rows.length) return null
  return <section aria-label={title}><h3 className="text-sm font-semibold text-cyan-200">{title}</h3><p className="mb-2 mt-1 text-xs text-slate-500">{note}</p><ol className="space-y-2">{rows.map(row => <li key={row.id} className="rounded-xl border border-white/10 bg-black/10 p-3">
    <div className="flex flex-wrap items-start justify-between gap-2"><div><p className="text-sm font-medium">{t(`finance.kind.${row.record_kind}`)} <span className="text-xs text-slate-400">· {t(`finance.basis.${row.record_basis}`)}</span></p><p className="mt-1 text-xs text-slate-400">{formatDate(row.period_start, { dateStyle: 'medium' })}{row.period_end ? ` – ${formatDate(row.period_end, { dateStyle: 'medium' })}` : ''}</p></div><strong className="whitespace-nowrap text-sm text-white">{formatAmount(row, t)}</strong></div>
    <p className="mt-2 text-xs text-slate-500">{t('finance.source')}: {row.source_label}{row.source_note ? ` · ${row.source_note}` : ''}</p>
    {row.supersedes_record_id && <p className="mt-1 text-xs text-amber-300">{t('finance.correctsRecord', { id: row.supersedes_record_id })}</p>}
  </li>)}</ol></section>
}

function formatAmount(row, t) {
  return row.unit === 'MONTHS' ? `${row.amount} ${t('finance.monthsUnit')}` : `${row.currency} ${row.amount}`
}
