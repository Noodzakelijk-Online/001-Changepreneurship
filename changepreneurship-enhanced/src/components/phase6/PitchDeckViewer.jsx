import React, { useRef, useState } from 'react'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import { useI18n } from '../../contexts/I18nContext'

function getSlides(content) {
  if (Array.isArray(content?.slides) && content.slides.length) return content.slides

  // Existing saved drafts predate the slide structure. Keep them reviewable by
  // presenting each saved section as a slide until the founder regenerates it.
  return (content?.sections || []).map(section => ({
    key: section.key,
    title: section.title,
    subtitle: '',
    items: section.items || [],
    evidence_ids: [],
  }))
}

function displayValue(value, missingLabel) {
  if (value === null || value === undefined || value === '' || (Array.isArray(value) && value.length === 0)) {
    return missingLabel
  }
  if (typeof value === 'string' || typeof value === 'number') return String(value)
  return JSON.stringify(value)
}

export default function PitchDeckViewer({ document }) {
  const { t } = useI18n()
  const content = document?.document_content || {}
  const slides = getSlides(content)
  const [activeIndex, setActiveIndex] = useState(0)
  const tabRefs = useRef([])

  if (!slides.length) return null

  const selectedIndex = Math.min(activeIndex, slides.length - 1)
  const slide = slides[selectedIndex]
  const items = Array.isArray(slide.items) ? slide.items : []
  const sources = [...new Set(items.map(item => item.source).filter(Boolean))]
  const evidenceCount = Array.isArray(slide.evidence_ids) ? slide.evidence_ids.length : 0
  const title = slide.title_key ? t(slide.title_key) : (slide.title || '')
  const subtitle = slide.subtitle_key ? t(slide.subtitle_key) : (slide.subtitle || '')

  const selectSlide = index => setActiveIndex(Math.max(0, Math.min(index, slides.length - 1)))
  const handleTabKeyDown = (event, index) => {
    const nextIndex = event.key === 'ArrowRight'
      ? (index + 1) % slides.length
      : event.key === 'ArrowLeft'
        ? (index - 1 + slides.length) % slides.length
        : event.key === 'Home'
          ? 0
          : event.key === 'End'
            ? slides.length - 1
            : null
    if (nextIndex === null) return
    event.preventDefault()
    selectSlide(nextIndex)
    tabRefs.current[nextIndex]?.focus()
  }

  return (
    <section className="space-y-4" aria-label={t('phase6.pitchDeck.viewer')} data-testid="phase6-pitch-deck-viewer">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm font-semibold text-cyan-200">{t('phase6.pitchDeck.draft')}</p>
        <p className="text-xs font-medium text-gray-300" aria-live="polite">
          {t('phase6.pitchDeck.slideCount', { current: selectedIndex + 1, total: slides.length })}
        </p>
      </div>

      <div className="grid gap-4 lg:grid-cols-[10.5rem_minmax(0,1fr)]">
        <div role="tablist" aria-label={t('phase6.pitchDeck.slideNavigation')} className="flex gap-2 overflow-x-auto pb-1 lg:flex-col lg:overflow-y-auto lg:overflow-x-hidden lg:pr-1">
          {slides.map((item, index) => {
            const selected = index === selectedIndex
            const itemTitle = item.title_key ? t(item.title_key) : (item.title || `${t('phase6.pitchDeck.slide')} ${index + 1}`)
            return (
              <button
                key={item.key || index}
                id={`pitch-deck-tab-${index}`}
                type="button"
                role="tab"
                aria-selected={selected}
                aria-controls="pitch-deck-slide-preview"
                tabIndex={selected ? 0 : -1}
                ref={element => { tabRefs.current[index] = element }}
                onKeyDown={event => handleTabKeyDown(event, index)}
                aria-label={t('phase6.pitchDeck.selectSlide', { number: index + 1, title: itemTitle })}
                onClick={() => selectSlide(index)}
                className={`flex min-w-36 items-center gap-2 rounded-lg border px-3 py-2 text-left text-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300 lg:min-h-16 lg:w-full ${selected ? 'border-cyan-400 bg-cyan-400/10 text-white' : 'border-gray-700/70 bg-gray-900/50 text-gray-400 hover:border-gray-500 hover:text-gray-200'}`}
              >
                <span className={`shrink-0 text-sm font-semibold ${selected ? 'text-cyan-300' : 'text-gray-500'}`}>{index + 1}</span>
                <span className="line-clamp-2 leading-4">{itemTitle}</span>
              </button>
            )
          })}
        </div>

        <div className="min-w-0 space-y-3">
          <article id="pitch-deck-slide-preview" role="tabpanel" tabIndex={0} aria-labelledby={`pitch-deck-tab-${selectedIndex}`} className="flex aspect-video min-h-[22rem] flex-col justify-between overflow-y-auto bg-white p-6 text-slate-900 shadow-lg sm:p-9 lg:min-h-0 lg:p-12" aria-label={t('phase6.pitchDeck.slidePreview')} data-testid="phase6-pitch-deck-slide">
            <div>
              <div className="mb-6 h-1 w-16 bg-cyan-500" aria-hidden="true" />
              <h3 className="max-w-3xl text-2xl font-semibold leading-tight tracking-tight sm:text-3xl lg:text-4xl">{title}</h3>
              {subtitle && <p className="mt-4 max-w-2xl text-sm leading-6 text-slate-600 sm:text-base">{subtitle}</p>}
            </div>

            {items.length > 0 && (
              <div className={`mt-7 grid gap-5 border-t border-slate-200 pt-5 ${items.length > 2 ? 'grid-cols-1 sm:grid-cols-2' : 'grid-cols-1 sm:grid-cols-2'}`}>
                {items.map((item, index) => {
                  const label = item.label_key ? t(`phase6.pitchDeck.field.${item.label_key}`) : item.label
                  return (
                    <div key={`${item.label || item.label_key || 'item'}-${index}`} className="min-w-0">
                      {label && <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p>}
                      <p className="mt-1 whitespace-pre-wrap break-words text-sm leading-6 text-slate-800 sm:text-base">{displayValue(item.value, t('phase6.pitchDeck.notProvided'))}</p>
                    </div>
                  )
                })}
              </div>
            )}
          </article>

          <div className="grid gap-3 border-b border-gray-700/60 pb-4 text-xs text-gray-400 sm:grid-cols-2">
            <div>
              <p className="mb-1 font-semibold text-gray-200">{t('phase6.pitchDeck.sources')}</p>
              {sources.length ? sources.map(source => <p key={source}>{source}</p>) : <p>{t('phase6.pitchDeck.noSource')}</p>}
            </div>
            <p className="self-end sm:text-right">
              {evidenceCount === 0
                ? t('phase6.pitchDeck.noEvidence')
                : t('phase6.pitchDeck.evidenceCount', { count: evidenceCount })}
            </p>
          </div>

          <div className="flex items-center justify-between gap-3">
            <button type="button" onClick={() => selectSlide(selectedIndex - 1)} disabled={selectedIndex === 0} className="inline-flex items-center gap-1 rounded-md border border-gray-700 px-3 py-2 text-xs font-semibold text-gray-200 transition hover:border-gray-500 disabled:cursor-not-allowed disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300">
              <ChevronLeft className="h-4 w-4" aria-hidden="true" />{t('phase6.pitchDeck.previous')}
            </button>
            <button type="button" onClick={() => selectSlide(selectedIndex + 1)} disabled={selectedIndex === slides.length - 1} className="inline-flex items-center gap-1 rounded-md bg-cyan-500 px-3 py-2 text-xs font-semibold text-slate-950 transition hover:bg-cyan-400 disabled:cursor-not-allowed disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300">
              {t('phase6.pitchDeck.next')}<ChevronRight className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>
      </div>
    </section>
  )
}
