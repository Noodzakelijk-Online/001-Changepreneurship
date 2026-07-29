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

const ARTICLES = [
  {
    id: 'getting-started',
    title: 'Getting started with your venture journey',
    summary: 'Begin with your dashboard, complete each unlocked phase, and use your results to decide what to do next.',
    path: '/dashboard',
    linkLabel: 'Open dashboard',
  },
  {
    id: 'phase-progress',
    title: 'Understanding phases and progress',
    summary: 'Phases unlock in order when their required work is complete. A blocked phase explains what is needed before you can continue.',
    path: '/assessment',
    linkLabel: 'Open assessments',
  },
  {
    id: 'evidence',
    title: 'Recording evidence',
    summary: 'Use the evidence ledger to capture customer conversations, market signals, tests, and other proof behind your venture decisions.',
    path: '/evidence-ledger',
    linkLabel: 'Open evidence ledger',
  },
  {
    id: 'actions',
    title: 'Reviewing recommended actions',
    summary: 'The Action Center shows proposed actions. Review the rationale and approve only actions you understand and want to take.',
    path: '/action-center',
    linkLabel: 'Open Action Center',
  },
  {
    id: 'privacy',
    title: 'Managing your privacy and data',
    summary: 'You can review consent choices, connected accounts, export your data, or permanently delete your account from the privacy area.',
    path: '/privacy',
    linkLabel: 'Open privacy settings',
  },
]

export default function HelpCenterPage() {
  const [query, setQuery] = useState('')
  const normalizedQuery = query.trim().toLowerCase()
  const results = useMemo(
    () => ARTICLES.filter(article => !normalizedQuery || `${article.title} ${article.summary}`.toLowerCase().includes(normalizedQuery)),
    [normalizedQuery],
  )

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      <div className="mx-auto max-w-3xl px-4 pb-8 pt-16 sm:px-6 md:py-8">
        <header className="mb-6 flex items-start gap-3">
          <span className="rounded-lg border border-cyan-500/20 bg-cyan-500/10 p-2.5">
            <HelpCircle aria-hidden="true" className="h-5 w-5 text-cyan-300" />
          </span>
          <div>
            <h1 className="text-xl font-bold">Help Center</h1>
            <p className="mt-1 text-sm text-slate-400">Find practical guidance for using Changepreneurship.</p>
          </div>
        </header>

        <form role="search" onSubmit={event => event.preventDefault()} className="relative mb-6">
          <label htmlFor="help-search" className="sr-only">Search help articles</label>
          <Search aria-hidden="true" className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <input
            id="help-search"
            type="search"
            value={query}
            onChange={event => setQuery(event.target.value)}
            placeholder="Search help articles"
            className="w-full rounded-lg border border-white/10 bg-white/[0.03] py-2.5 pl-10 pr-3 text-sm text-white placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-cyan-400"
          />
        </form>

        <p aria-live="polite" className="mb-3 text-sm text-slate-400">
          {results.length} {results.length === 1 ? 'article' : 'articles'} found{normalizedQuery ? ` for “${query.trim()}”` : ''}.
        </p>

        {results.length === 0 ? (
          <section className="rounded-xl border border-white/[0.08] bg-white/[0.02] px-5 py-8 text-center">
            <h2 className="text-sm font-semibold">No matching help articles</h2>
            <p className="mt-1 text-sm text-slate-400">Try a different word, or return to the dashboard for your next step.</p>
            <Link to="/dashboard" className="mt-4 inline-flex rounded-md border border-cyan-400/30 px-3 py-2 text-sm font-medium text-cyan-200 transition-colors hover:bg-cyan-500/10">Open dashboard</Link>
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
