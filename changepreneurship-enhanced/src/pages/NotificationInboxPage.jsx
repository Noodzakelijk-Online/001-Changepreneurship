/**
 * NotificationInboxPage
 *
 * Route: /notifications
 * API: GET /api/v1/notifications, POST /api/v1/notifications/:id/read,
 *      POST /api/v1/notifications/:id/dismiss, and /notifications/reminders
 */
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router'
import { Bell, Check, Loader2, RefreshCw, Trash2 } from 'lucide-react'
import apiService from '@/services/api.js'
import { useAuth } from '@/contexts/AuthContext.jsx'
import { useI18n } from '@/contexts/I18nContext.jsx'
import { notificationInternalPath } from '@/lib/internalNavigation.js'
import { buildNotificationListQuery } from './notificationListQuery.js'
import { notificationOwnerKey, runOwnerBoundRequest } from './notificationOwnerSession.js'
import {
  buildReminderListQuery,
  mergeReminderRecords,
  reminderOperationForPayload,
} from './notificationReminderPagination.js'

export default function NotificationInboxPage() {
  const { isAuthenticated, user } = useAuth()
  const capturedSession = apiService.captureSession()
  const sessionGeneration = capturedSession.generation
  const sessionToken = capturedSession.token
  const ownerSession = useMemo(
    () => ({ generation: sessionGeneration, token: sessionToken }),
    [sessionGeneration, sessionToken],
  )
  const ownerKey = notificationOwnerKey({
    isAuthenticated,
    sessionGeneration,
    userId: user?.id,
  })

  if (!ownerKey) return null
  return <NotificationInboxContent key={ownerKey} ownerSession={ownerSession} />
}

function NotificationInboxContent({ ownerSession }) {
  const { formatDate, t } = useI18n()
  const [notifications, setNotifications] = useState([])
  const [nextCursor, setNextCursor] = useState(null)
  const [reminders, setReminders] = useState([])
  const [nextReminderCursor, setNextReminderCursor] = useState(null)
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState('')
  const [reminderError, setReminderError] = useState('')
  const [reminderRetry, setReminderRetry] = useState(null)
  const [remindersLoading, setRemindersLoading] = useState(false)
  const [remindersLoadingMore, setRemindersLoadingMore] = useState(false)
  const [unreadOnly, setUnreadOnly] = useState(false)
  const [busyId, setBusyId] = useState(null)
  const [announcement, setAnnouncement] = useState('')
  const [reminderForm, setReminderForm] = useState({ title: '', dueAt: '', recurrence: '' })
  const [reminderSaving, setReminderSaving] = useState(false)
  const [cancellingReminderId, setCancellingReminderId] = useState(null)
  const [retryingReminderId, setRetryingReminderId] = useState(null)
  const notificationLoadSequence = useRef(0)
  const reminderLoadSequence = useRef(0)
  const reminderOperation = useRef(null)
  const reminderMutationPending = (
    cancellingReminderId !== null || retryingReminderId !== null
  )
  const isOwnerSessionCurrent = useCallback(
    () => apiService.isSessionCurrent(ownerSession),
    [ownerSession],
  )
  const requestForOwner = useCallback(
    request => runOwnerBoundRequest({
      isSessionCurrent: session => apiService.isSessionCurrent(session),
      ownerSession,
      request,
    }),
    [ownerSession],
  )

  const loadNotifications = useCallback(async ({ before = null, append = false } = {}) => {
    if (!isOwnerSessionCurrent()) return
    const requestSequence = notificationLoadSequence.current + 1
    notificationLoadSequence.current = requestSequence
    if (append) setLoadingMore(true)
    else {
      setLoading(true)
      setLoadingMore(false)
    }
    setError('')
    const query = buildNotificationListQuery({ before, unreadOnly })
    const outcome = await requestForOwner(
      () => apiService.get(`/v1/notifications?${query}`),
    )
    if (outcome.stale || requestSequence !== notificationLoadSequence.current) return
    const result = outcome.result
    if (result.success) {
      const incoming = Array.isArray(result.data?.notifications) ? result.data.notifications : []
      setNotifications(current => append
        ? [...current, ...incoming.filter(item => !current.some(existing => existing.id === item.id))]
        : incoming)
      setNextCursor(result.data?.pagination?.next_cursor || null)
    } else {
      setError(result.error || t('notifications.error.load'))
    }
    setLoading(false)
    setLoadingMore(false)
  }, [isOwnerSessionCurrent, requestForOwner, t, unreadOnly])

  const loadReminders = useCallback(async ({ cursor = null, append = false } = {}) => {
    if (!isOwnerSessionCurrent()) return
    const requestSequence = reminderLoadSequence.current + 1
    reminderLoadSequence.current = requestSequence
    if (append) setRemindersLoadingMore(true)
    else {
      setRemindersLoading(true)
      setRemindersLoadingMore(false)
      setNextReminderCursor(null)
    }
    setReminderError('')
    setReminderRetry(null)
    const query = buildReminderListQuery(cursor)
    const outcome = await requestForOwner(
      () => apiService.get(`/v1/notifications/reminders?${query}`),
    )
    if (outcome.stale || requestSequence !== reminderLoadSequence.current) {
      if (append) setRemindersLoadingMore(false)
      else setRemindersLoading(false)
      return
    }
    const result = outcome.result
    if (result.success) {
      const incoming = Array.isArray(result.data?.reminders) ? result.data.reminders : []
      setReminders(current => mergeReminderRecords(append ? current : [], incoming))
      setNextReminderCursor(result.data?.pagination?.next_cursor || null)
    } else if (
      append
      && result.status === 409
      && result.data?.error_code === 'REMINDER_CURSOR_STALE'
    ) {
      setRemindersLoadingMore(false)
      setNextReminderCursor(null)
      setAnnouncement(t('notifications.reminders.notice.refreshed'))
      await loadReminders()
      return
    } else {
      setReminderError(result.error || t('notifications.reminders.error.load'))
      setReminderRetry({ cursor, append })
    }
    if (append) setRemindersLoadingMore(false)
    else setRemindersLoading(false)
  }, [isOwnerSessionCurrent, requestForOwner, t])

  useEffect(() => {
    loadNotifications()
    return () => {
      notificationLoadSequence.current += 1
    }
  }, [loadNotifications])

  useEffect(() => {
    loadReminders()
    return () => {
      reminderLoadSequence.current += 1
    }
  }, [loadReminders])

  const visibleNotifications = useMemo(
    () => unreadOnly ? notifications.filter(notification => !notification.is_read) : notifications,
    [notifications, unreadOnly],
  )

  const updateNotification = async (notification, action) => {
    if (busyId !== null || !isOwnerSessionCurrent()) return
    setBusyId(notification.id)
    setAnnouncement('')
    const outcome = await requestForOwner(
      () => apiService.post(`/v1/notifications/${notification.id}/${action}`, {}),
    )
    if (outcome.stale) return
    const result = outcome.result
    if (!result.success) {
      setError(result.error || t(action === 'read' ? 'notifications.error.markRead' : 'notifications.error.dismiss'))
    } else if (action === 'dismiss') {
      setNotifications(current => current.filter(item => item.id !== notification.id))
      setAnnouncement(t('notifications.notice.dismissed'))
    } else {
      setNotifications(current => current.map(item => item.id === notification.id ? { ...item, ...result.data?.notification, is_read: true } : item))
      setAnnouncement(t('notifications.notice.read'))
    }
    setBusyId(null)
  }

  const scheduleReminder = async event => {
    event.preventDefault()
    if (
      reminderSaving
      || reminderMutationPending
      || remindersLoading
      || remindersLoadingMore
      || !isOwnerSessionCurrent()
      || !reminderForm.title.trim()
      || !reminderForm.dueAt
    ) return
    const dueAt = new Date(reminderForm.dueAt)
    if (Number.isNaN(dueAt.getTime()) || dueAt <= new Date()) {
      setReminderError(t('notifications.reminders.error.future'))
      setReminderRetry(null)
      return
    }
    setReminderSaving(true)
    setReminderError('')
    setReminderRetry(null)
    const recurrence = reminderForm.recurrence ? Number(reminderForm.recurrence) : null
    const reminderPayload = {
      title: reminderForm.title.trim(),
      due_at: dueAt.toISOString(),
      recurrence_seconds: recurrence,
    }
    const operation = reminderOperationForPayload(
      reminderOperation.current,
      reminderPayload,
    )
    reminderOperation.current = operation
    const outcome = await requestForOwner(
      () => apiService.post('/v1/notifications/reminders', {
        ...reminderPayload,
        operation_id: operation.operationId,
      }),
    )
    if (outcome.stale) {
      setReminderSaving(false)
      return
    }
    const result = outcome.result
    if (result.success) {
      reminderOperation.current = null
      setReminderForm({ title: '', dueAt: '', recurrence: '' })
      setAnnouncement(t('notifications.reminders.notice.scheduled'))
      await loadReminders()
    } else {
      setReminderError(result.error || t('notifications.reminders.error.schedule'))
    }
    setReminderSaving(false)
  }

  const updateReminderForm = (field, value) => {
    reminderOperation.current = null
    setReminderForm(current => ({ ...current, [field]: value }))
  }

  const cancelReminder = async reminder => {
    if (
      reminderSaving
      || reminderMutationPending
      || remindersLoading
      || remindersLoadingMore
      || !isOwnerSessionCurrent()
    ) return
    setCancellingReminderId(reminder.id)
    setReminderError('')
    setReminderRetry(null)
    const outcome = await requestForOwner(
      () => apiService.post(`/v1/notifications/reminders/${reminder.id}/cancel`, {}),
    )
    if (outcome.stale) {
      setCancellingReminderId(null)
      return
    }
    const result = outcome.result
    if (result.success) {
      setAnnouncement(t('notifications.reminders.notice.cancelled'))
      setCancellingReminderId(null)
      await loadReminders()
    } else {
      setReminderError(result.error || t('notifications.reminders.error.cancel'))
      setCancellingReminderId(null)
    }
  }

  const retryReminder = async reminder => {
    if (
      reminderSaving
      || reminderMutationPending
      || remindersLoading
      || remindersLoadingMore
      || !isOwnerSessionCurrent()
    ) return
    setRetryingReminderId(reminder.id)
    setReminderError('')
    setReminderRetry(null)
    const outcome = await requestForOwner(
      () => apiService.post(`/v1/notifications/reminders/${reminder.id}/retry`, {}),
    )
    if (outcome.stale) {
      setRetryingReminderId(null)
      return
    }
    const result = outcome.result
    if (result.success) {
      setAnnouncement(t('notifications.reminders.notice.retried'))
      await loadReminders()
    } else {
      setReminderError(result.error || t('notifications.reminders.error.retry'))
    }
    setRetryingReminderId(null)
  }

  return (
    <div className="min-h-screen bg-background text-foreground">
      <div className="mx-auto max-w-3xl px-4 pb-8 pt-16 sm:px-6 md:py-8">
        <header className="mb-6 flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <span className="rounded-lg border border-primary/20 bg-primary/10 p-2.5">
              <Bell aria-hidden="true" className="h-5 w-5 text-primary" />
            </span>
            <div>
              <h1 className="text-xl font-bold">{t('notifications.title')}</h1>
              <p className="mt-1 text-sm text-muted-foreground">{t('notifications.subtitle')}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => { loadNotifications(); loadReminders() }}
            disabled={loading || remindersLoading || remindersLoadingMore || reminderSaving || reminderMutationPending}
            className="inline-flex items-center gap-2 rounded-lg border border-border px-3 py-2 text-sm text-foreground transition-colors hover:bg-muted disabled:opacity-50"
          >
            <RefreshCw aria-hidden="true" className={`h-4 w-4 ${loading || remindersLoading ? 'animate-spin' : ''}`} />
            {t('common.refresh')}
          </button>
        </header>

        <div aria-live="polite" className="sr-only">{announcement}</div>

        <details aria-busy={remindersLoading || remindersLoadingMore} className="mb-4 rounded-lg border border-border bg-muted px-4 py-3">
          <summary className="cursor-pointer text-sm font-medium text-foreground">{t('notifications.reminders.schedule')}</summary>
          <form onSubmit={scheduleReminder} className="mt-3 grid gap-3 sm:grid-cols-2">
            <label className="grid gap-1 text-sm text-foreground sm:col-span-2">
              {t('notifications.reminders.about')}
              <input
                required
                maxLength={255}
                disabled={reminderSaving}
                value={reminderForm.title}
                onChange={event => updateReminderForm('title', event.target.value)}
                className="rounded-md border border-border bg-background px-3 py-2 text-foreground disabled:opacity-50"
              />
            </label>
            <label className="grid gap-1 text-sm text-foreground">
              {t('notifications.reminders.when')}
              <input
                required
                type="datetime-local"
                disabled={reminderSaving}
                value={reminderForm.dueAt}
                onChange={event => updateReminderForm('dueAt', event.target.value)}
                className="rounded-md border border-border bg-background px-3 py-2 text-foreground disabled:opacity-50"
              />
            </label>
            <label className="grid gap-1 text-sm text-foreground">
              {t('notifications.reminders.repeat')}
              <select disabled={reminderSaving} value={reminderForm.recurrence} onChange={event => updateReminderForm('recurrence', event.target.value)} className="rounded-md border border-border bg-background px-3 py-2 text-foreground disabled:opacity-50">
                <option value="">{t('notifications.reminders.noRepeat')}</option>
                <option value="86400">{t('notifications.reminders.daily')}</option>
                <option value="604800">{t('notifications.reminders.weekly')}</option>
              </select>
            </label>
            <button type="submit" disabled={reminderSaving || reminderMutationPending || remindersLoading || remindersLoadingMore} className="min-h-11 justify-self-start rounded-md bg-primary px-3 py-2 text-sm font-medium text-foreground hover:bg-primary disabled:opacity-50">
              {reminderSaving ? t('common.saving') : t('notifications.reminders.schedule')}
            </button>
          </form>
          {reminderError && (
            <div role="alert" className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-md border border-red-500/25 bg-red-500/10 px-3 py-2 text-xs text-red-700">
              <span>{reminderError}</span>
              {reminderRetry && <button type="button" onClick={() => loadReminders(reminderRetry)} className="min-h-11 rounded border border-red-300/30 px-2 py-1">{t('common.tryAgain')}</button>}
            </div>
          )}
          {remindersLoading && <p role="status" className="mt-3 flex items-center gap-2 text-xs text-muted-foreground"><Loader2 aria-hidden="true" className="h-3.5 w-3.5 animate-spin" />{t('notifications.reminders.loading')}</p>}
          {reminders.length > 0 && (
            <ul aria-label={t('notifications.reminders.scheduledLabel')} className="mt-4 divide-y divide-white/[0.08] text-sm">
              {reminders.map(reminder => {
                const failed = reminder.status === 'FAILED'
                return (
                  <li key={reminder.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-foreground">
                    <div className="min-w-0 break-words">
                      <span><span className="font-medium text-foreground">{reminder.title}</span> · {formatDate(reminder.due_at, { dateStyle: 'medium', timeStyle: 'short' })}</span>
                      {failed && <p className="mt-1 text-xs text-red-700">{t('notifications.reminders.failed')}</p>}
                    </div>
                    {failed ? (
                      <button
                        type="button"
                        aria-busy={retryingReminderId === reminder.id}
                        disabled={reminderSaving || reminderMutationPending || remindersLoading || remindersLoadingMore}
                        onClick={() => retryReminder(reminder)}
                        className="inline-flex min-h-11 items-center gap-1.5 rounded-md border border-red-300/25 px-2.5 text-xs text-red-700 hover:bg-red-500/10 disabled:opacity-50"
                      >
                        {retryingReminderId === reminder.id && <Loader2 aria-hidden="true" className="h-3.5 w-3.5 animate-spin" />}
                        {t(retryingReminderId === reminder.id ? 'notifications.reminders.retrying' : 'notifications.reminders.retry')}
                      </button>
                    ) : (
                      <button
                        type="button"
                        aria-busy={cancellingReminderId === reminder.id}
                        disabled={reminderSaving || reminderMutationPending || remindersLoading || remindersLoadingMore}
                        onClick={() => cancelReminder(reminder)}
                        className="inline-flex min-h-11 items-center gap-1.5 rounded-md px-2.5 text-xs text-muted-foreground hover:bg-muted hover:text-foreground disabled:opacity-50"
                      >
                        {cancellingReminderId === reminder.id && <Loader2 aria-hidden="true" className="h-3.5 w-3.5 animate-spin" />}
                        {t(cancellingReminderId === reminder.id ? 'notifications.reminders.cancelling' : 'common.cancel')}
                      </button>
                    )}
                  </li>
                )
              })}
            </ul>
          )}
          {nextReminderCursor && (
            <button
              type="button"
              disabled={remindersLoadingMore || reminderSaving || reminderMutationPending}
              onClick={() => loadReminders({ cursor: nextReminderCursor, append: true })}
              className="mt-3 inline-flex min-h-11 items-center rounded-md border border-border px-3 py-2 text-sm text-foreground hover:bg-muted disabled:opacity-50"
            >
              {remindersLoadingMore ? t('common.loading') : t('notifications.loadMore')}
            </button>
          )}
        </details>

        <div className="mb-4 flex items-center justify-between rounded-lg border border-border bg-muted px-4 py-3">
          <label htmlFor="unread-notifications" className="text-sm text-foreground">{t('notifications.unreadOnly')}</label>
          <input
            id="unread-notifications"
            type="checkbox"
            checked={unreadOnly}
            onChange={event => setUnreadOnly(event.target.checked)}
            className="h-4 w-4 rounded border-border accent-primary"
          />
        </div>

        {error && (
          <div role="alert" className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-red-500/25 bg-red-500/10 px-4 py-3 text-sm text-red-700">
            <span>{error}</span>
            <button type="button" onClick={loadNotifications} className="rounded-md border border-red-300/30 px-2 py-1 text-xs font-medium hover:bg-red-500/10">
              {t('common.tryAgain')}
            </button>
          </div>
        )}

        {loading ? (
          <p role="status" className="flex items-center gap-2 py-8 text-sm text-muted-foreground">
            <Loader2 aria-hidden="true" className="h-4 w-4 animate-spin" /> {t('notifications.loading')}
          </p>
        ) : !error && visibleNotifications.length === 0 ? (
          <section className="rounded-xl border border-border bg-muted px-5 py-10 text-center">
            <Bell aria-hidden="true" className="mx-auto h-6 w-6 text-muted-foreground" />
            <h2 className="mt-3 text-sm font-semibold">{t(unreadOnly ? 'notifications.empty.unreadTitle' : 'notifications.empty.title')}</h2>
            <p className="mt-1 text-sm text-muted-foreground">{t(unreadOnly ? 'notifications.empty.unreadDescription' : 'notifications.empty.description')}</p>
          </section>
        ) : (
          <ul aria-label={t('notifications.listLabel')} className="space-y-3">
            {visibleNotifications.map(notification => {
              const path = notificationInternalPath(notification.data)
              const busy = busyId === notification.id
              return (
                <li key={notification.id} className={`rounded-xl border p-4 ${notification.is_read ? 'border-border bg-muted' : 'border-primary/25 bg-primary/[0.06]'}`}>
                  <article>
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <h2 className="text-sm font-semibold text-foreground">{notification.title}</h2>
                        {notification.body && <p className="mt-1 text-sm leading-relaxed text-foreground">{notification.body}</p>}
                        {notification.created_at && <time className="mt-2 block text-xs text-muted-foreground" dateTime={notification.created_at}>{formatDate(notification.created_at, { dateStyle: 'medium', timeStyle: 'short' })}</time>}
                      </div>
                      {!notification.is_read && <span className="mt-1 h-2.5 w-2.5 shrink-0 rounded-full bg-primary" aria-label={t('notifications.unread')} />}
                    </div>
                    <div className="mt-4 flex flex-wrap items-center gap-2">
                      {path && <Link to={path} className="rounded-md border border-primary/30 px-2.5 py-1.5 text-xs font-medium text-primary transition-colors hover:bg-primary/10">{t('notifications.viewUpdate')}</Link>}
                      {!notification.is_read && (
                        <button type="button" disabled={busy} onClick={() => updateNotification(notification, 'read')} className="inline-flex items-center gap-1.5 rounded-md border border-border px-2.5 py-1.5 text-xs font-medium text-foreground transition-colors hover:bg-muted disabled:opacity-50">
                          {busy ? <Loader2 aria-hidden="true" className="h-3.5 w-3.5 animate-spin" /> : <Check aria-hidden="true" className="h-3.5 w-3.5" />}
                          {t('notifications.markRead')}
                        </button>
                      )}
                      <button type="button" disabled={busy} onClick={() => updateNotification(notification, 'dismiss')} className="inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium text-muted-foreground transition-colors hover:bg-muted hover:text-foreground disabled:opacity-50">
                        <Trash2 aria-hidden="true" className="h-3.5 w-3.5" /> {t('notifications.dismiss')}
                      </button>
                    </div>
                  </article>
                </li>
              )
            })}
          </ul>
        )}
        {!loading && nextCursor && (
          <button type="button" disabled={loadingMore} onClick={() => loadNotifications({ before: nextCursor, append: true })} className="mt-4 rounded-md border border-border px-3 py-2 text-sm text-foreground hover:bg-muted disabled:opacity-50">
            {loadingMore ? t('common.loading') : t('notifications.loadMore')}
          </button>
        )}
      </div>
    </div>
  )
}
