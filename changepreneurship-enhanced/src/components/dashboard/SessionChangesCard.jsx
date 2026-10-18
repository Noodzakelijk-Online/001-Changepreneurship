import React, { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { ArrowRight, Clock3 } from 'lucide-react'
import { useI18n } from '../../contexts/I18nContext'
import apiService from '../../services/api'

export default function SessionChangesCard() {
  const { t, formatDate } = useI18n()
  const [changes, setChanges] = useState([])

  useEffect(() => {
    let active = true
    apiService.request('/v1/venture/session-diff')
      .then(result => {
        if (active && result.success && result.data?.has_previous_session) {
          setChanges(Array.isArray(result.data.changes) ? result.data.changes : [])
        }
      })
      .catch(() => {})
    return () => { active = false }
  }, [])

  if (!changes.length) return null

  return (
    <section
      className="rounded-xl border border-sky-500/20 bg-sky-500/5 p-4"
      aria-labelledby="session-changes-title"
      data-testid="session-changes-card"
    >
      <div className="flex items-start gap-3">
        <Clock3 className="mt-0.5 h-4 w-4 shrink-0 text-sky-400" aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <h2 id="session-changes-title" className="text-sm font-semibold text-white">
            {t('dashboard.sessionChanges.title')}
          </h2>
          <ul className="mt-2 space-y-1.5">
            {changes.slice(0, 5).map((change, index) => (
              <li key={`${change.action_id}-${change.at}-${index}`} className="text-xs text-slate-300">
                {t(`dashboard.sessionChanges.event.${change.event}`)}
                <time className="ml-2 text-slate-500" dateTime={change.at}>
                  {formatDate(change.at, { dateStyle: 'medium', timeStyle: 'short' })}
                </time>
              </li>
            ))}
          </ul>
          <Link
            to="/action-center"
            className="mt-3 inline-flex items-center gap-1 text-xs text-sky-400 hover:text-sky-300"
          >
            {t('dashboard.sessionChanges.review')} <ArrowRight className="h-3 w-3" aria-hidden="true" />
          </Link>
        </div>
      </div>
    </section>
  )
}
