import React, { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { ArrowLeft, CheckCircle2, Loader2, ShieldCheck } from 'lucide-react'
import apiService from '../services/api.js'
import { useI18n } from '../contexts/I18nContext.jsx'

const BASELINE_STATUS_OPTIONS = [
  'ACTIVE', 'PAUSED', 'PIVOTED', 'STOPPED', 'NOT_STARTED', 'UNKNOWN',
]
const RESPONSE_STATUS_OPTIONS = [
  'ACTIVE', 'PAUSED', 'PIVOTED', 'CLOSED_RESPONSIBLY',
  'CLOSED_WITH_LOSS', 'SOLD_MERGED', 'UNKNOWN',
]
const BOOLEAN_FIELDS = [
  'first_external_commitment', 'formal_launch', 'revenue_or_funding',
  'responsible_stop', 'debt_increased', 'founder_reported_harm',
]

function createIdempotencyKey() {
  if (!globalThis.crypto?.randomUUID) throw new Error('Secure random IDs are unavailable.')
  return `outcome-${globalThis.crypto.randomUUID()}`
}

export default function OutcomeFollowUpPage() {
  const { formatDate, t } = useI18n()
  const [searchParams] = useSearchParams()
  const followUpId = searchParams.get('followUpId')
  const [baseline, setBaseline] = useState(null)
  const [checkpoints, setCheckpoints] = useState([])
  const [snapshots, setSnapshots] = useState([])
  const [ventures, setVentures] = useState([])
  const [ventureId, setVentureId] = useState('')
  const [lastActivePhase, setLastActivePhase] = useState('')
  const [showStart, setShowStart] = useState(false)
  const [checkpoint, setCheckpoint] = useState(null)
  const [response, setResponse] = useState(null)
  const [insolvencyReportingConsent, setInsolvencyReportingConsent] = useState(false)
  const [insolvencyStatus, setInsolvencyStatus] = useState('')
  const [insolvencyEventDate, setInsolvencyEventDate] = useState('')
  const [status, setStatus] = useState('UNKNOWN')
  const [activation, setActivation] = useState('')
  const [answers, setAnswers] = useState({})
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [needsConsent, setNeedsConsent] = useState(false)
  const attemptKey = useRef(null)

  const loadSeries = useCallback(async () => {
    setLoading(true)
    const [seriesResult, ventureResult] = await Promise.all([
      apiService.get('/v1/outcome-snapshots?per_page=100'),
      apiService.get('/v1/phase2/history?per_page=100'),
    ])
    if (seriesResult.success) setSnapshots(seriesResult.data?.snapshots || [])
    else {
      setNeedsConsent(seriesResult.status === 403)
      setError(seriesResult.status === 403 ? t('outcomes.error.consent') : (seriesResult.error || t('outcomes.error.load')))
    }
    if (ventureResult.success) setVentures(ventureResult.data?.versions || [])
    setLoading(false)
  }, [t])

  const loadCheckpoint = useCallback(async () => {
    if (!followUpId || !/^\d+$/.test(followUpId)) {
      setLoading(false)
      if (followUpId) setError(t('outcomes.error.notFound'))
      return
    }
    setLoading(true)
    const result = await apiService.get(`/v1/outcome-follow-ups/${followUpId}`)
    if (result.success) {
      setCheckpoint(result.data?.follow_up || null)
      setBaseline(result.data?.snapshot || null)
      setResponse(result.data?.response || null)
      setInsolvencyReportingConsent(result.data?.insolvency_reporting_consent === true)
      setInsolvencyStatus(result.data?.response?.insolvency_status || '')
      setInsolvencyEventDate(result.data?.response?.insolvency_event_date || '')
      if (!result.data?.follow_up) setError(t('outcomes.error.notFound'))
    } else {
      setNeedsConsent(result.status === 403)
      setError(result.status === 403 ? t('outcomes.error.consent') : (result.error || t('outcomes.error.load')))
    }
    setLoading(false)
  }, [followUpId, t])

  useEffect(() => {
    if (followUpId) loadCheckpoint()
    else loadSeries()
  }, [followUpId, loadCheckpoint, loadSeries])

  async function startTracking(event) {
    event.preventDefault()
    if (saving) return
    setSaving(true)
    setError('')
    setNeedsConsent(false)
    setNotice('')
    const payload = {
      venture_id: ventureId === '' ? null : Number(ventureId),
      last_active_phase: lastActivePhase === '' ? null : Number(lastActivePhase),
      outcome_status: status,
      activation_level: activation === '' ? null : Number(activation),
    }
    const fingerprint = JSON.stringify(payload)
    if (attemptKey.current?.fingerprint !== fingerprint) {
      try { attemptKey.current = { fingerprint, key: createIdempotencyKey() } } catch (cause) {
      setError(cause.message)
      setSaving(false)
      return
      }
    }
    const result = await apiService.request('/v1/outcome-snapshots', {
      method: 'POST',
      headers: { 'Idempotency-Key': attemptKey.current.key },
      body: JSON.stringify(payload),
    })
    if (!result.success) {
      setNeedsConsent(result.status === 403)
      setError(result.status === 403 ? t('outcomes.error.consent') : (result.error || t('outcomes.error.save')))
      setSaving(false)
      return
    }
    attemptKey.current = null
    const snapshotId = result.data?.snapshot?.id
    if (!snapshotId) {
      setError(t('outcomes.error.load'))
      setSaving(false)
      return
    }
    const schedule = await apiService.get(`/v1/outcome-snapshots/${snapshotId}`)
    if (schedule.success) {
      setBaseline(schedule.data?.snapshot || result.data.snapshot)
      setCheckpoints(schedule.data?.checkpoints || [])
      setNotice(t('outcomes.started'))
    } else {
      setBaseline(result.data.snapshot)
      setNotice(t('outcomes.startedScheduleUnavailable'))
    }
    setSaving(false)
  }

  async function submitResponse(event) {
    event.preventDefault()
    if (!checkpoint || saving || response) return
    const payload = { venture_status: status }
    if (activation !== '') payload.activation_level = Number(activation)
    for (const field of BOOLEAN_FIELDS) {
      if (answers[field] === 'yes') payload[field] = true
      if (answers[field] === 'no') payload[field] = false
    }
    if (checkpoint.checkpoint === '10Y' && insolvencyReportingConsent && insolvencyStatus) {
      payload.insolvency_status = insolvencyStatus
      if (insolvencyEventDate) payload.insolvency_event_date = insolvencyEventDate
    }
    setSaving(true)
    setError('')
    const result = await apiService.post(
      `/v1/outcome-follow-ups/${checkpoint.id}/responses`,
      payload,
    )
    if (result.success) {
      setResponse(result.data?.response || payload)
      setNotice(t('outcomes.responseSaved'))
    } else {
      setError(result.error || t('outcomes.error.save'))
    }
    setSaving(false)
  }

  const isOpen = checkpoint?.status === 'DUE' && !response

  return (
    <main className="min-h-screen bg-[#0a0a0f] px-4 pb-12 pt-8 text-white sm:px-6">
      <div className="mx-auto max-w-3xl space-y-6">
        <Link to="/consent-settings" className="inline-flex items-center gap-2 text-sm text-slate-400 hover:text-white">
          <ArrowLeft aria-hidden="true" className="h-4 w-4" /> {t('outcomes.backToPrivacy')}
        </Link>
        <header className="rounded-2xl border border-indigo-400/20 bg-gradient-to-br from-indigo-500/10 to-cyan-500/5 p-6">
          <div className="flex items-start gap-3">
            <ShieldCheck aria-hidden="true" className="mt-1 h-6 w-6 shrink-0 text-cyan-300" />
            <div>
              <h1 className="text-2xl font-semibold">{t('outcomes.title')}</h1>
              <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-300">{t('outcomes.description')}</p>
            </div>
          </div>
        </header>

        {error && <div role="alert" className="rounded-lg border border-red-400/30 bg-red-500/10 p-3 text-sm text-red-200"><p>{error}</p>{needsConsent && <Link to="/consent-settings" className="mt-2 inline-block underline underline-offset-2">{t('consent.title')}</Link>}</div>}
        {notice && <p role="status" className="rounded-lg border border-emerald-400/30 bg-emerald-500/10 p-3 text-sm text-emerald-200">{notice}</p>}

        {loading ? (
          <p role="status" className="flex items-center gap-2 text-sm text-slate-400"><Loader2 className="h-4 w-4 animate-spin" /> {t('outcomes.loading')}</p>
        ) : checkpoint ? (
          <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-6">
            <div className="mb-5">
              <p className="text-xs uppercase tracking-wide text-cyan-300">{t('outcomes.checkpoint', { checkpoint: checkpoint.checkpoint })}</p>
              <h2 className="mt-1 text-lg font-semibold">{t('outcomes.responseTitle')}</h2>
              {checkpoint.scheduled_for && <p className="mt-1 text-sm text-slate-400">{formatDate(checkpoint.scheduled_for, { dateStyle: 'long' })}</p>}
            </div>
            {response ? (
              <p className="flex items-center gap-2 rounded-lg bg-emerald-500/10 p-4 text-sm text-emerald-200"><CheckCircle2 aria-hidden="true" className="h-5 w-5" /> {t('outcomes.alreadyCompleted')}</p>
            ) : !isOpen ? (
              <p className="rounded-lg bg-white/5 p-4 text-sm text-slate-300">{t('outcomes.notDue')}</p>
            ) : (
              <form onSubmit={submitResponse} className="space-y-5">
                <OutcomeFields status={status} setStatus={setStatus} activation={activation} setActivation={setActivation} answers={answers} setAnswers={setAnswers} t={t} />
                {checkpoint.checkpoint === '10Y' && <InsolvencyOutcomeField
                  consented={insolvencyReportingConsent}
                  status={insolvencyStatus}
                  setStatus={setInsolvencyStatus}
                  eventDate={insolvencyEventDate}
                  setEventDate={setInsolvencyEventDate}
                  t={t}
                />}
                <button type="submit" disabled={saving} className="rounded-lg bg-indigo-500 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-400 disabled:opacity-50">
                  {saving ? t('outcomes.saving') : t('outcomes.submitResponse')}
                </button>
              </form>
            )}
          </section>
        ) : baseline ? (
          <section className="space-y-4 rounded-2xl border border-white/10 bg-white/[0.03] p-6">
            <div>
              <p className="text-sm text-emerald-200">{t('outcomes.baselineSaved', { date: formatDate(baseline.recorded_at, { dateStyle: 'medium' }) })}</p>
              <h2 className="mt-4 text-lg font-semibold">{t('outcomes.scheduleTitle')}</h2>
            </div>
            {checkpoints.length ? (
              <ol className="grid gap-2 sm:grid-cols-2">
                {checkpoints.map(item => <li key={item.id} className="flex justify-between gap-3 rounded-lg border border-white/10 bg-black/10 px-3 py-2 text-sm"><span>{t(`outcomes.period.${item.checkpoint}`)}</span><span className="text-slate-400">{formatDate(item.scheduled_for, { dateStyle: 'medium' })}</span></li>)}
              </ol>
            ) : <p className="text-sm text-slate-400">{t('outcomes.scheduleUnavailable')}</p>}
            <button type="button" onClick={() => { setBaseline(null); setCheckpoints([]); setShowStart(false); loadSeries() }} className="text-sm text-cyan-300 underline underline-offset-4">{t('outcomes.backToSeries')}</button>
          </section>
        ) : (
          <>
          {!showStart ? (
            <section className="space-y-4 rounded-2xl border border-white/10 bg-white/[0.03] p-6">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div><h2 className="text-lg font-semibold">{t('outcomes.seriesTitle')}</h2><p className="mt-1 text-sm text-slate-400">{t('outcomes.seriesDescription')}</p></div>
                <button type="button" onClick={() => setShowStart(true)} className="rounded-lg bg-indigo-500 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-400">{t('outcomes.startAnother')}</button>
              </div>
              {snapshots.length ? <ol className="space-y-3">{snapshots.map(({ snapshot, checkpoints: items }) => <li key={snapshot.id} className="rounded-xl border border-white/10 bg-black/10 p-4">
                <p className="text-sm font-medium">{t('outcomes.baselineSaved', { date: formatDate(snapshot.recorded_at, { dateStyle: 'medium' }) })}</p>
                <p className="mt-1 text-xs text-slate-400">{snapshot.venture_id ? `${t('outcomes.venture')} ${snapshot.venture_id}` : t('outcomes.unassignedVenture')} · {t(`outcomes.status.${snapshot.outcome_status}`)}</p>
                <ol className="mt-3 grid gap-2 sm:grid-cols-2">{items.map(item => <li key={item.id} className="flex items-center justify-between gap-3 rounded-lg border border-white/10 px-3 py-2 text-sm"><span>{t(`outcomes.period.${item.checkpoint}`)} · {formatDate(item.scheduled_for, { dateStyle: 'medium' })}</span>{item.status === 'DUE' ? <Link className="text-cyan-300 underline" to={`/outcome-follow-up?followUpId=${item.id}`}>{t('outcomes.openCheckIn')}</Link> : <span className="text-slate-400">{t(`outcomes.checkpointStatus.${item.status}`)}</span>}</li>)}</ol>
              </li>)}</ol> : <p className="rounded-lg bg-white/5 p-4 text-sm text-slate-300">{t('outcomes.noSeries')}</p>}
            </section>
          ) : (
          <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-6">
            <h2 className="text-lg font-semibold">{t('outcomes.startTitle')}</h2>
            <p className="mt-2 text-sm leading-6 text-slate-400">{t('outcomes.startNotice')}</p>
            <form onSubmit={startTracking} className="mt-6 space-y-5">
              <label className="block space-y-1.5 text-sm"><span className="text-slate-200">{t('outcomes.venture')}</span><select value={ventureId} onChange={event => setVentureId(event.target.value)} className="w-full rounded-lg border border-white/10 bg-[#11121a] px-3 py-2.5 text-white"><option value="">{t('outcomes.unassignedVenture')}</option>{ventures.map(item => <option key={item.id} value={item.id}>{t('outcomes.ventureVersion', { version: item.version, status: item.status || '' })}</option>)}</select></label>
              <label className="block max-w-xs space-y-1.5 text-sm"><span className="text-slate-200">{t('outcomes.lastPhase')}</span><select value={lastActivePhase} onChange={event => setLastActivePhase(event.target.value)} className="w-full rounded-lg border border-white/10 bg-[#11121a] px-3 py-2.5 text-white"><option value="">{t('outcomes.optional')}</option>{[1, 2, 3, 4, 5, 6, 7].map(phase => <option key={phase} value={phase}>{phase}</option>)}</select></label>
              <OutcomeFields status={status} setStatus={setStatus} activation={activation} setActivation={setActivation} answers={answers} setAnswers={setAnswers} t={t} baseline />
              <button type="submit" disabled={saving} className="rounded-lg bg-indigo-500 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-400 disabled:opacity-50">
                {saving ? t('outcomes.saving') : t('outcomes.startButton')}
              </button>
            </form>
            <button type="button" onClick={() => setShowStart(false)} className="mt-4 text-sm text-cyan-300 underline underline-offset-4">{t('outcomes.backToSeries')}</button>
          </section>
          )}
          </>
        )}
      </div>
    </main>
  )
}

function OutcomeFields({ status, setStatus, activation, setActivation, answers, setAnswers, t, baseline = false }) {
  return (
    <>
      <label className="block space-y-1.5 text-sm">
        <span className="text-slate-200">{t('outcomes.status')}</span>
        <select value={status} onChange={event => setStatus(event.target.value)} className="w-full rounded-lg border border-white/10 bg-[#11121a] px-3 py-2.5 text-white">
          {(baseline ? BASELINE_STATUS_OPTIONS : RESPONSE_STATUS_OPTIONS).map(value => <option key={value} value={value}>{t(`outcomes.status.${value}`)}</option>)}
        </select>
      </label>
      <label className="block max-w-xs space-y-1.5 text-sm">
        <span className="text-slate-200">{t('outcomes.activation')}</span>
        <input type="number" min="0" max="8" step="1" value={activation} onChange={event => setActivation(event.target.value)} placeholder={t('outcomes.optional')} className="w-full rounded-lg border border-white/10 bg-[#11121a] px-3 py-2.5 text-white placeholder:text-slate-600" />
      </label>
      {!baseline && <div className="grid gap-4 sm:grid-cols-2">{BOOLEAN_FIELDS.map(field => (
        <label key={field} className="space-y-1.5 text-sm">
          <span className="block text-slate-200">{t(`outcomes.question.${field}`)}</span>
          <select value={answers[field] || ''} onChange={event => setAnswers(previous => ({ ...previous, [field]: event.target.value }))} className="w-full rounded-lg border border-white/10 bg-[#11121a] px-3 py-2.5 text-white">
            <option value="">{t('outcomes.notAnswered')}</option>
            <option value="yes">{t('outcomes.yes')}</option>
            <option value="no">{t('outcomes.no')}</option>
          </select>
        </label>
      ))}</div>}
    </>
  )
}

function InsolvencyOutcomeField({ consented, status, setStatus, eventDate, setEventDate, t }) {
  return (
    <fieldset className="space-y-3 rounded-xl border border-amber-300/20 bg-amber-300/5 p-4">
      <legend className="px-1 text-sm font-semibold text-amber-100">{t('outcomes.insolvency.title')}</legend>
      <p className="text-xs leading-5 text-slate-300">{t('outcomes.insolvency.notice')}</p>
      {consented ? (
        <>
          <label className="block space-y-1.5 text-sm">
            <span className="text-slate-200">{t('outcomes.insolvency.question')}</span>
            <select value={status} onChange={event => {
              const nextStatus = event.target.value
              setStatus(nextStatus)
              if (!['BANKRUPTCY', 'INSOLVENCY'].includes(nextStatus)) setEventDate('')
            }} className="w-full rounded-lg border border-white/10 bg-[#11121a] px-3 py-2.5 text-white">
              <option value="">{t('outcomes.notAnswered')}</option>
              {['BANKRUPTCY', 'INSOLVENCY', 'NO_KNOWN_EVENT', 'UNKNOWN', 'PREFER_NOT_TO_SAY'].map(value => <option key={value} value={value}>{t(`outcomes.insolvency.status.${value}`)}</option>)}
            </select>
          </label>
          {['BANKRUPTCY', 'INSOLVENCY'].includes(status) && <label className="block max-w-xs space-y-1.5 text-sm">
            <span className="text-slate-200">{t('outcomes.insolvency.eventDate')}</span>
            <input type="date" max={new Date().toISOString().slice(0, 10)} value={eventDate} onChange={event => setEventDate(event.target.value)} className="w-full rounded-lg border border-white/10 bg-[#11121a] px-3 py-2.5 text-white" />
          </label>}
        </>
      ) : (
        <Link to="/consent-settings" className="text-sm font-medium text-cyan-300 underline underline-offset-2">{t('outcomes.insolvency.consentLink')}</Link>
      )}
    </fieldset>
  )
}
