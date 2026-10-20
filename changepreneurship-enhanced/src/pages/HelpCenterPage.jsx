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
    <div className="min-h-screen bg-background text-foreground">
      <div className="mx-auto max-w-3xl px-4 pb-8 pt-16 sm:px-6 md:py-8">
        <header className="mb-6 flex items-start gap-3">
          <span className="rounded-lg border border-primary/20 bg-primary/10 p-2.5">
            <HelpCircle aria-hidden="true" className="h-5 w-5 text-primary" />
          </span>
          <div>
            <h1 className="text-xl font-bold">{t('help.title')}</h1>
            <p className="mt-1 text-sm text-muted-foreground">{t('help.subtitle')}</p>
          </div>
        </header>

        <form role="search" onSubmit={event => event.preventDefault()} className="relative mb-6">
          <label htmlFor="help-search" className="sr-only">{t('help.search')}</label>
          <Search aria-hidden="true" className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <input
            id="help-search"
            type="search"
            value={query}
            onChange={event => setQuery(event.target.value)}
            placeholder={t('help.search')}
            className="w-full rounded-lg border border-border bg-muted py-2.5 pl-10 pr-3 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary"
          />
        </form>

        <p aria-live="polite" className="mb-3 text-sm text-muted-foreground">
          {t(results.length === 1 ? 'help.results.one' : 'help.results.many', {
            count: results.length,
            query: normalizedQuery ? t('help.results.forQuery', { query: query.trim() }) : '',
          })}
        </p>

        {results.length === 0 ? (
          <section className="rounded-xl border border-border bg-muted px-5 py-8 text-center">
            <h2 className="text-sm font-semibold">{t('help.empty.title')}</h2>
            <p className="mt-1 text-sm text-muted-foreground">{t('help.empty.description')}</p>
            <Link to="/dashboard" className="mt-4 inline-flex rounded-md border border-primary/30 px-3 py-2 text-sm font-medium text-primary transition-colors hover:bg-primary/10">{t('help.openDashboard')}</Link>
          </section>
        ) : (
          <Accordion type="single" collapsible className="rounded-xl border border-border bg-muted px-4">
            {results.map(article => (
              <AccordionItem key={article.id} value={article.id}>
                <AccordionTrigger>{article.title}</AccordionTrigger>
                <AccordionContent className="space-y-3 text-foreground">
                  <p className="leading-relaxed">{article.summary}</p>
                  <Link to={article.path} className="inline-flex rounded-md border border-primary/30 px-2.5 py-1.5 text-xs font-medium text-primary transition-colors hover:bg-primary/10">{article.linkLabel}</Link>
                </AccordionContent>
              </AccordionItem>
            ))}
          </Accordion>
        )}
      </div>
    </div>
  )
}
