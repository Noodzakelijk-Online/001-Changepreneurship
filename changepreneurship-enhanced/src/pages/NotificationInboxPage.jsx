/**
 * NotificationInboxPage
 *
 * Route: /notifications
 * API: GET /api/v1/notifications, POST /api/v1/notifications/:id/read,
 *      POST /api/v1/notifications/:id/dismiss
 */
import React, { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router'
import { Bell, Check, Loader2, RefreshCw, Trash2 } from 'lucide-react'
import apiService from '@/services/api.js'

function formatDate(value) {
  if (!value) return ''
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? ''
    : date.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

function safeInternalPath(data) {
  const path = data?.path || data?.href || data?.route
  return typeof path === 'string' && path.startsWith('/') && !path.startsWith('//') ? path : null
}

export default function NotificationInboxPage() {
  const [notifications, setNotifications] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [unreadOnly, setUnreadOnly] = useState(false)
  const [busyId, setBusyId] = useState(null)
  const [announcement, setAnnouncement] = useState('')

  const loadNotifications = useCallback(async () => {
    setLoading(true)
    setError('')
    const result = await apiService.get('/v1/notifications')
    if (result.success) {
      setNotifications(Array.isArray(result.data?.notifications) ? result.data.notifications : [])
    } else {
      setError(result.error || 'Notifications could not be loaded.')
    }
    setLoading(false)
  }, [])

  useEffect(() => { loadNotifications() }, [loadNotifications])

  const visibleNotifications = useMemo(
    () => unreadOnly ? notifications.filter(notification => !notification.is_read) : notifications,
    [notifications, unreadOnly],
  )

  const updateNotification = async (notification, action) => {
    if (busyId !== null) return
    setBusyId(notification.id)
    setAnnouncement('')
    const result = await apiService.post(`/v1/notifications/${notification.id}/${action}`, {})
    if (!result.success) {
      setError(result.error || `Notification could not be ${action === 'read' ? 'marked as read' : 'dismissed'}.`)
    } else if (action === 'dismiss') {
      setNotifications(current => current.filter(item => item.id !== notification.id))
      setAnnouncement('Notification dismissed.')
    } else {
      setNotifications(current => current.map(item => item.id === notification.id ? { ...item, ...result.data?.notification, is_read: true } : item))
      setAnnouncement('Notification marked as read.')
    }
    setBusyId(null)
  }

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      <div className="mx-auto max-w-3xl px-4 pb-8 pt-16 sm:px-6 md:py-8">
        <header className="mb-6 flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <span className="rounded-lg border border-indigo-500/20 bg-indigo-500/10 p-2.5">
              <Bell aria-hidden="true" className="h-5 w-5 text-indigo-300" />
            </span>
            <div>
              <h1 className="text-xl font-bold">Notifications</h1>
              <p className="mt-1 text-sm text-slate-400">Updates about your venture, actions, and progress.</p>
            </div>
          </div>
          <button
            type="button"
            onClick={loadNotifications}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-lg border border-white/10 px-3 py-2 text-sm text-slate-300 transition-colors hover:bg-white/5 disabled:opacity-50"
          >
            <RefreshCw aria-hidden="true" className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </header>

        <div aria-live="polite" className="sr-only">{announcement}</div>

        <div className="mb-4 flex items-center justify-between rounded-lg border border-white/[0.08] bg-white/[0.02] px-4 py-3">
          <label htmlFor="unread-notifications" className="text-sm text-slate-300">Show unread only</label>
          <input
            id="unread-notifications"
            type="checkbox"
            checked={unreadOnly}
            onChange={event => setUnreadOnly(event.target.checked)}
            className="h-4 w-4 rounded border-slate-500 accent-indigo-500"
          />
        </div>

        {error && (
          <div role="alert" className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-red-500/25 bg-red-500/10 px-4 py-3 text-sm text-red-200">
            <span>{error}</span>
            <button type="button" onClick={loadNotifications} className="rounded-md border border-red-300/30 px-2 py-1 text-xs font-medium hover:bg-red-500/10">
              Try again
            </button>
          </div>
        )}

        {loading ? (
          <p role="status" className="flex items-center gap-2 py-8 text-sm text-slate-400">
            <Loader2 aria-hidden="true" className="h-4 w-4 animate-spin" /> Loading notifications…
          </p>
        ) : visibleNotifications.length === 0 ? (
          <section className="rounded-xl border border-white/[0.08] bg-white/[0.02] px-5 py-10 text-center">
            <Bell aria-hidden="true" className="mx-auto h-6 w-6 text-slate-500" />
            <h2 className="mt-3 text-sm font-semibold">{unreadOnly ? 'You are all caught up' : 'No notifications yet'}</h2>
            <p className="mt-1 text-sm text-slate-400">{unreadOnly ? 'There are no unread updates.' : 'Important updates will appear here.'}</p>
          </section>
        ) : (
          <ul aria-label="Notifications" className="space-y-3">
            {visibleNotifications.map(notification => {
              const path = safeInternalPath(notification.data)
              const busy = busyId === notification.id
              return (
                <li key={notification.id} className={`rounded-xl border p-4 ${notification.is_read ? 'border-white/[0.08] bg-white/[0.02]' : 'border-indigo-500/25 bg-indigo-500/[0.06]'}`}>
                  <article>
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <h2 className="text-sm font-semibold text-white">{notification.title}</h2>
                        {notification.body && <p className="mt-1 text-sm leading-relaxed text-slate-300">{notification.body}</p>}
                        {notification.created_at && <time className="mt-2 block text-xs text-slate-500" dateTime={notification.created_at}>{formatDate(notification.created_at)}</time>}
                      </div>
                      {!notification.is_read && <span className="mt-1 h-2.5 w-2.5 shrink-0 rounded-full bg-indigo-400" aria-label="Unread" />}
                    </div>
                    <div className="mt-4 flex flex-wrap items-center gap-2">
                      {path && <Link to={path} className="rounded-md border border-indigo-400/30 px-2.5 py-1.5 text-xs font-medium text-indigo-200 transition-colors hover:bg-indigo-500/10">View update</Link>}
                      {!notification.is_read && (
                        <button type="button" disabled={busy} onClick={() => updateNotification(notification, 'read')} className="inline-flex items-center gap-1.5 rounded-md border border-white/10 px-2.5 py-1.5 text-xs font-medium text-slate-300 transition-colors hover:bg-white/5 disabled:opacity-50">
                          {busy ? <Loader2 aria-hidden="true" className="h-3.5 w-3.5 animate-spin" /> : <Check aria-hidden="true" className="h-3.5 w-3.5" />}
                          Mark as read
                        </button>
                      )}
                      <button type="button" disabled={busy} onClick={() => updateNotification(notification, 'dismiss')} className="inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium text-slate-400 transition-colors hover:bg-white/5 hover:text-white disabled:opacity-50">
                        <Trash2 aria-hidden="true" className="h-3.5 w-3.5" /> Dismiss
                      </button>
                    </div>
                  </article>
                </li>
              )
            })}
          </ul>
        )}
      </div>
    </div>
  )
}
