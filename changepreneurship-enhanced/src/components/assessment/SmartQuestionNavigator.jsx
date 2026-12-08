import React, { useMemo, useState } from 'react'
import { ArrowRight, Check, ChevronDown, ListFilter, Lock, Search } from 'lucide-react'
import { useI18n } from '../../contexts/I18nContext.jsx'
import { filterNavigatorItems, resolveReturnTarget } from './smartQuestionNavigatorState.js'

/**
 * Smart Question Navigator replacing basic numbered details boxes.
 * Provides:
 *  - Interactive segmented progress strip (answered / current / open / locked)
 *  - One-click "Return to Question X" jump pill when reviewing an earlier question
 *  - Inline searchable & filterable answer overview with live truncated previews
 */
export default function SmartQuestionNavigator({
  items = [],
  currentIndex = 0,
  furthestIndex = 0,
  onSelectIndex,
  disabled = false,
}) {
  const { locale } = useI18n()
  const nl = locale === 'nl'
  const [overviewOpen, setOverviewOpen] = useState(false)
  const [filter, setFilter] = useState('all')
  const [query, setQuery] = useState('')

  const answeredCount = useMemo(
    () => items.filter(item => item.answered).length,
    [items],
  )
  const returnTarget = useMemo(
    () => resolveReturnTarget({ currentIndex, furthestIndex, items }),
    [currentIndex, furthestIndex, items],
  )
  const filteredItems = useMemo(
    () => filterNavigatorItems(items, { filter, query }),
    [items, filter, query],
  )

  if (!items.length) return null

  return (
    <section
      className="cp-smart-nav"
      aria-label={nl ? 'Slimme vragennavigatie' : 'Smart question navigator'}
      data-testid="smart-question-navigator"
    >
      <div className="cp-smart-nav-top">
        <div
          className="cp-smart-nav-segments"
          role="navigation"
          aria-label={nl ? 'Vragenvoortgang per stap' : 'Question progress strip'}
        >
          {items.map((item, idx) => {
            const isCurrent = idx === currentIndex
            const stateClass = isCurrent
              ? 'is-current'
              : item.locked
                ? 'is-locked'
                : item.answered
                  ? 'is-answered'
                  : 'is-open'
            return (
              <button
                key={item.id || idx}
                type="button"
                disabled={disabled || item.locked}
                className={`cp-smart-segment ${stateClass}`}
                aria-current={isCurrent ? 'step' : undefined}
                aria-label={`${nl ? 'Vraag' : 'Question'} ${idx + 1}: ${item.title}`}
                title={`${idx + 1}. ${item.title}${item.preview ? ` — ${item.preview}` : ''}`}
                onClick={() => onSelectIndex(idx, item)}
              >
                <span className="cp-smart-segment-dot">
                  {item.answered && !isCurrent
                    ? <Check size={11} aria-hidden="true" />
                    : item.locked
                      ? <Lock size={10} aria-hidden="true" />
                      : idx + 1}
                </span>
              </button>
            )
          })}
        </div>

        <div className="cp-smart-nav-controls">
          {returnTarget && (
            <button
              type="button"
              className="cp-smart-return-pill"
              data-testid="smart-nav-return-pill"
              disabled={disabled}
              onClick={() => onSelectIndex(returnTarget.index, items[returnTarget.index])}
            >
              <span>{nl ? `Terug naar vraag ${returnTarget.index + 1}` : `Return to Q${returnTarget.index + 1}`}</span>
              <ArrowRight size={13} aria-hidden="true" />
            </button>
          )}
          <button
            type="button"
            className="cp-smart-overview-toggle"
            data-testid="smart-answer-overview-toggle"
            aria-expanded={overviewOpen}
            disabled={disabled}
            onClick={() => setOverviewOpen(prev => !prev)}
          >
            <ListFilter size={14} aria-hidden="true" />
            <span>
              {nl
                ? `Antwoorden (${answeredCount}/${items.length})`
                : `Answers (${answeredCount}/${items.length})`}
            </span>
            <ChevronDown
              size={14}
              aria-hidden="true"
              style={{ transform: overviewOpen ? 'rotate(180deg)' : 'none', transition: 'transform .15s' }}
            />
          </button>
        </div>
      </div>

      {overviewOpen && (
        <div className="cp-smart-overview-panel" data-testid="smart-answer-overview-panel">
          <div className="cp-smart-overview-toolbar">
            <div className="cp-smart-search-wrap">
              <Search size={14} aria-hidden="true" />
              <input
                type="search"
                className="cp-smart-search-input"
                aria-label={nl ? 'Zoek vraag of antwoord' : 'Search questions or answers'}
                placeholder={nl ? 'Zoek in vragen of ingevulde tekst…' : 'Search questions or your answers…'}
                value={query}
                onChange={e => setQuery(e.target.value)}
              />
            </div>
            <div className="cp-smart-filter-pills" role="group" aria-label={nl ? 'Filter vragen' : 'Filter questions'}>
              {[
                ['all', nl ? 'Alle' : 'All'],
                ['answered', nl ? 'Ingevuld' : 'Answered'],
                ['open', nl ? 'Open' : 'Open'],
              ].map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  className={`cp-smart-filter-pill ${filter === key ? 'is-active' : ''}`}
                  onClick={() => setFilter(key)}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          <div className="cp-smart-overview-list">
            {filteredItems.length === 0 ? (
              <p className="cp-smart-empty">
                {nl ? 'Geen vragen gevonden voor dit filter.' : 'No questions match this filter.'}
              </p>
            ) : (
              filteredItems.map(item => (
                <button
                  key={item.id || item.index}
                  type="button"
                  disabled={disabled || item.locked}
                  data-testid={`smart-overview-item-${item.index + 1}`}
                  className={`cp-smart-overview-row ${item.index === currentIndex ? 'is-current' : ''}`}
                  onClick={() => {
                    onSelectIndex(item.index, item)
                    setOverviewOpen(false)
                  }}
                >
                  <span className={`cp-smart-row-num ${item.answered ? 'is-answered' : ''}`}>
                    {item.answered ? <Check size={13} aria-hidden="true" /> : item.index + 1}
                  </span>
                  <span className="cp-smart-row-body">
                    <strong>{item.title}</strong>
                    <small>{item.preview}</small>
                  </span>
                  <span className="cp-smart-row-status">
                    {item.locked
                      ? (nl ? 'Vergrendeld' : 'Locked')
                      : item.index === currentIndex
                        ? (nl ? 'Nu open' : 'Current')
                        : item.answered
                          ? (nl ? 'Bekijken' : 'Review')
                          : (nl ? 'Invullen' : 'Answer')}
                  </span>
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </section>
  )
}
