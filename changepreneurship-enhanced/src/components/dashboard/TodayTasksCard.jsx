import React from 'react'
import { Link } from 'react-router'
import { ArrowRight, CheckCircle2, ClipboardList, ShieldAlert, Zap } from 'lucide-react'
import { useI18n } from '../../contexts/I18nContext'
import { prefetchRoute } from '../../lib/routePrefetch.js'

const TASK_STYLE = {
  recommended: { icon: Zap, color: 'text-cyan-300', border: 'border-cyan-500/20' },
  blocker: { icon: ShieldAlert, color: 'text-amber-300', border: 'border-amber-500/20' },
  approval: { icon: CheckCircle2, color: 'text-emerald-300', border: 'border-emerald-500/20' },
}

export default function TodayTasksCard({ tasks }) {
  const { t } = useI18n()
  return (
    <section className="rounded-2xl border border-white/10 bg-gradient-to-br from-slate-900/90 to-black p-5" aria-labelledby="today-tasks-heading" data-testid="today-tasks-card">
      <div className="flex items-start justify-between gap-3 mb-4">
        <div className="flex items-center gap-3">
          <span className="rounded-xl bg-white/5 p-2"><ClipboardList className="h-4 w-4 text-cyan-300" /></span>
          <div>
            <h2 id="today-tasks-heading" className="text-white font-semibold">{t('dashboard.todayTasks.title')}</h2>
            <p className="text-xs text-slate-400">{t('dashboard.todayTasks.subtitle')}</p>
          </div>
        </div>
        {tasks.length > 0 && <span className="rounded-full border border-white/10 px-2 py-1 text-[11px] text-slate-300">{tasks.length === 1 ? t('dashboard.todayTasks.oneItem') : t('dashboard.todayTasks.items', { count: tasks.length })}</span>}
      </div>

      {tasks.length === 0 ? (
        <p className="rounded-xl border border-white/5 bg-white/[0.02] px-4 py-3 text-sm text-slate-400">{t('dashboard.todayTasks.empty')}</p>
      ) : (
        <ul className="space-y-2">
          {tasks.map(task => {
            const style = TASK_STYLE[task.kind] || TASK_STYLE.recommended
            const Icon = style.icon
            return (
              <li key={task.id}>
                <Link
                  to={task.href}
                  onMouseEnter={() => prefetchRoute(task.href)}
                  onFocus={() => prefetchRoute(task.href)}
                  className={`flex items-center justify-between gap-3 rounded-xl border ${style.border} bg-white/[0.02] px-3 py-3 transition-colors hover:bg-white/[0.05]`}
                >
                  <span className="flex min-w-0 items-start gap-3">
                    <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${style.color}`} />
                    <span className="min-w-0">
                      <span className="block text-sm font-medium text-slate-100">{task.title || t(task.titleKey, task.titleValues)}</span>
                      <span className="mt-0.5 block text-xs text-slate-400">{task.detail || t(task.detailKey, task.detailValues)}</span>
                    </span>
                  </span>
                  <ArrowRight className="h-4 w-4 shrink-0 text-slate-500" />
                </Link>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}
