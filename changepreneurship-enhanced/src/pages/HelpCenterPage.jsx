/**
 * HelpCenterPage
 *
 * Route: /help
 * Static guidance intentionally keeps basic help usable when the API is unavailable.
 */
import React, { useMemo, useState } from 'react'
import { Link } from 'react-router'
import { HelpCircle, Search } from 'lucide-react'
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from '@/components/ui/accordion.jsx'
import { useI18n } from '../contexts/I18nContext.jsx'

const ARTICLE_DEFS = [
  {
    id: 'getting-started',
    titleKey: 'help.article.gettingStarted.title',
    summaryKey: 'help.article.gettingStarted.summary',
    path: '/dashboard',
    linkKey: 'help.openDashboard',
  },
  {
    id: 'phase-progress',
    titleKey: 'help.article.phaseProgress.title',
    summaryKey: 'help.article.phaseProgress.summary',
    path: '/assessment',
    linkKey: 'help.openAssessments',
  },
  {
    id: 'evidence',
    titleKey: 'help.article.evidence.title',
    summaryKey: 'help.article.evidence.summary',
    path: '/evidence-ledger',
    linkKey: 'help.openEvidence',
  },
  {
    id: 'actions',
    titleKey: 'help.article.actions.title',
    summaryKey: 'help.article.actions.summary',
    path: '/action-center',
    linkKey: 'help.openActions',
  },
  {
    id: 'privacy',
    titleKey: 'help.article.privacy.title',
    summaryKey: 'help.article.privacy.summary',
    path: '/privacy',
    linkKey: 'help.openPrivacy',
  },
]

export default function HelpCenterPage() {
  const { t } = useI18n()
  const [query, setQuery] = useState('')
  const articles = useMemo(() => ARTICLE_DEFS.map(article => ({
    ...article,
    title: t(article.titleKey),
    summary: t(article.summaryKey),
    linkLabel: t(article.linkKey),
  })), [t])
  const normalizedQuery = query.trim().toLowerCase()
  const results = useMemo(
    () => articles.filter(article => !normalizedQuery || `${article.title} ${article.summary}`.toLowerCase().includes(normalizedQuery)),
    [articles, normalizedQuery],
  )

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      <div className="mx-auto max-w-3xl px-4 pb-8 pt-16 sm:px-6 md:py-8">
        <header className="mb-6 flex items-start gap-3">
          <span className="rounded-lg border border-cyan-500/20 bg-cyan-500/10 p-2.5">
            <HelpCircle aria-hidden="true" className="h-5 w-5 text-cyan-300" />
          </span>
          <div>
            <h1 className="text-xl font-bold">{t('help.title')}</h1>
            <p className="mt-1 text-sm text-slate-400">{t('help.subtitle')}</p>
          </div>
        </header>

        <form role="search" onSubmit={event => event.preventDefault()} className="relative mb-6">
          <label htmlFor="help-search" className="sr-only">{t('help.search')}</label>
          <Search aria-hidden="true" className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <input
            id="help-search"
            type="search"
            value={query}
            onChange={event => setQuery(event.target.value)}
            placeholder={t('help.search')}
            className="w-full rounded-lg border border-white/10 bg-white/[0.03] py-2.5 pl-10 pr-3 text-sm text-white placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-cyan-400"
          />
        </form>

        <p aria-live="polite" className="mb-3 text-sm text-slate-400">
          {t(results.length === 1 ? 'help.results.one' : 'help.results.many', {
            count: results.length,
            query: normalizedQuery ? t('help.results.forQuery', { query: query.trim() }) : '',
          })}
        </p>

        {results.length === 0 ? (
          <section className="rounded-xl border border-white/[0.08] bg-white/[0.02] px-5 py-8 text-center">
            <h2 className="text-sm font-semibold">{t('help.empty.title')}</h2>
            <p className="mt-1 text-sm text-slate-400">{t('help.empty.description')}</p>
            <Link to="/dashboard" className="mt-4 inline-flex rounded-md border border-cyan-400/30 px-3 py-2 text-sm font-medium text-cyan-200 transition-colors hover:bg-cyan-500/10">{t('help.openDashboard')}</Link>
          </section>
        ) : (
          <Accordion type="single" collapsible className="rounded-xl border border-white/[0.08] bg-white/[0.02] px-4">
            {results.map(article => (
              <AccordionItem key={article.id} value={article.id}>
                <AccordionTrigger>{article.title}</AccordionTrigger>
                <AccordionContent className="space-y-3 text-slate-300">
                  <p className="leading-relaxed">{article.summary}</p>
                  <Link to={article.path} className="inline-flex rounded-md border border-cyan-400/30 px-2.5 py-1.5 text-xs font-medium text-cyan-200 transition-colors hover:bg-cyan-500/10">{article.linkLabel}</Link>
                </AccordionContent>
              </AccordionItem>
            ))}
          </Accordion>
        )}
      </div>
    </div>
  )
}
