import apiService from '../services/api.js'
import { parsePrivacyExecutionStatus } from './privacyExecutionStatus.js'

export const CONSENT_CATEGORIES = Object.freeze([
  { key: 'ASSESSMENT_DATA', label: 'consent.assessment', required: true },
  { key: 'AI_PROCESSING', label: 'consent.ai' },
  { key: 'BENCHMARK_SHARING', label: 'consent.benchmark' },
  { key: 'EXTERNAL_OUTREACH', label: 'consent.outreach' },
  { key: 'ACCOUNT_CONNECTION', label: 'consent.connections' },
  { key: 'SENSITIVE_DATA', label: 'consent.sensitive' },
  { key: 'LONGITUDINAL_OUTCOME_FOLLOWUP', label: 'consent.followup', notice: true },
  { key: 'OUTCOME_INSOLVENCY_REPORTING', label: 'consent.insolvency', notice: true },
  { key: 'OUTCOME_AGGREGATE_SHARING', label: 'consent.aggregate', notice: true },
].map(Object.freeze))

export function parseConsentSnapshot(data, ownerId) {
  if (!Number.isSafeInteger(ownerId) || ownerId <= 0 || data?.user_id !== ownerId) {
    throw new Error('Consent owner unavailable')
  }
  const consent = {}
  for (const { key } of CONSENT_CATEGORIES) {
    if (typeof data?.consent?.[key]?.granted !== 'boolean') {
      throw new Error('Consent status unavailable')
    }
    consent[key] = data.consent[key].granted
  }
  return Object.freeze({ consent: Object.freeze(consent), execution: parsePrivacyExecutionStatus(data.execution) })
}

/** One owner/session lifetime; no timers, mutation retries or optimistic consent. */
export function createConsentSettingsController(api, ownerId, onChange) {
  const session = api.captureSession()
  let active = true
  let busy = false
  let state = Object.freeze({ phase: 'loading', consent: null, execution: null, pendingCategory: '', notice: null })
  const current = () => active && api.isSessionCurrent(session)
  function publish(update) {
    if (!current()) return
    state = Object.freeze({ ...state, ...update })
    onChange(state)
  }
  async function read(notice = null) {
    publish({ phase: 'loading', consent: null, execution: null, notice })
    try {
      const result = (api && api !== apiService)
        ? await api.request('/v1/consent/status')
        : await apiService.request('/v1/consent/status')
      if (!current() || result?.stale) return false
      if (!result?.success) throw new Error('Consent snapshot unavailable')
      const snapshot = parseConsentSnapshot(result.data, ownerId)
      const readbackNotice = notice?.key === 'consent.savedStatusUnavailable'
        ? { ...notice, key: 'consent.saved' }
        : notice?.key === 'consent.changeUnconfirmed' ? { key: 'consent.reloaded' } : notice
      const category = CONSENT_CATEGORIES.find(item => item.label === readbackNotice?.category)
      const refreshedNotice = readbackNotice?.key === 'consent.saved'
        ? { ...readbackNotice, granted: snapshot.consent[category.key] } : readbackNotice
      publish({ phase: 'ready', ...snapshot, notice: refreshedNotice })
      return true
    } catch {
      publish({ phase: 'unavailable', consent: null, execution: null,
        notice: notice?.key === 'consent.saved' ? { ...notice, key: 'consent.savedStatusUnavailable' } : notice })
      return false
    }
  }
  async function load() {
    if (!current() || busy) return false
    busy = true
    try { return await read(state.notice) } finally { busy = false }
  }
  async function toggle(key) {
    const category = CONSENT_CATEGORIES.find(item => item.key === key)
    if (!current() || busy || state.phase !== 'ready' || !category || category.required) return false
    busy = true
    const granted = !state.consent[key]
    publish({ pendingCategory: key, notice: null })
    try {
      const result = await api.request(granted ? '/v1/consent/grant' : '/v1/consent/revoke', {
        method: 'POST',
        body: JSON.stringify({ categories: [key],
          ...(key === 'OUTCOME_INSOLVENCY_REPORTING' ? { consent_text_version: 'insolvency-v1' } : {}) }),
      })
      if (!current() || result?.stale) return false
      if (!result?.success) throw new Error('Consent change unconfirmed')
      return await read({ key: 'consent.saved', category: category.label, granted })
    } catch {
      // The write may have committed despite a lost response. Never invite a
      // duplicate POST; discard old choices and offer an explicit read instead.
      publish({ phase: 'unavailable', consent: null, execution: null, notice: { key: 'consent.changeUnconfirmed' } })
      return false
    } finally {
      busy = false
      publish({ pendingCategory: '' })
    }
  }
  return Object.freeze({ load, toggle, dispose: () => { active = false } })
}
