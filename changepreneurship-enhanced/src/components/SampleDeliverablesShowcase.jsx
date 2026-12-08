import React, { useState } from 'react';
import { Building2, CheckCircle2, FileText, ShieldAlert } from 'lucide-react';

const SAMPLES = [
  {
    id: 'readiness',
    icon: ShieldAlert,
    tabEn: 'Founder Readiness Profile',
    tabNl: 'Founder Readiness Profiel',
    badge: 'PHASE 1 · EVIDENCE GATE',
    titleEn: 'CareSync Intake — Readiness & Runway Gate',
    titleNl: 'CareSync Intake — Gereedheid & Runway Poort',
    metrics: [
      { labelEn: 'Financial Runway', labelNl: 'Financiële Runway', value: '4.2 months (Above 3m threshold)' },
      { labelEn: 'Weekly Focus', labelNl: 'Wekelijkse Focus', value: '18 hrs/wk alongside part-time role' },
      { labelEn: 'Recommended Posture', labelNl: 'Aanbevolen Houding', value: 'Conditional Go — Stabilize pilot cash' },
    ],
    notesEn: [
      'Blocker prevented: Hiring agencies before 5 validated clinical buyer calls.',
      'Concrete action: Cap build spend at €500 until 3 clinic managers confirm manual hours lost.',
    ],
    notesNl: [
      'Blokkade voorkomen: Bureaus inhuren vóór 5 gevalideerde gesprekken.',
      'Concrete actie: Beperk bouwkosten tot €500 totdat 3 praktijkmanagers urenverlies bevestigen.',
    ],
  },
  {
    id: 'verdict',
    icon: FileText,
    tabEn: 'Market Validity Verdict',
    tabNl: 'Marktvalidatie Oordeel',
    badge: 'PHASE 3 · PROCEED_WITH_CONDITIONS',
    titleEn: 'Automated Claims Reconciliation — Evidence Verdict',
    titleNl: 'Automatische Declaratiecontrole — Bewijsoordeel',
    metrics: [
      { labelEn: 'Direct Interviews', labelNl: 'Directe Interviews', value: '4 logged (Strength: DIRECT)' },
      { labelEn: 'Customer Survey Signals', labelNl: 'Klantonderzoek', value: '9 / 12 scored pain ≥ 4/5' },
      { labelEn: 'Unproven Beliefs Remaining', labelNl: 'Onbewezen Aannames', value: '1 pricing assumption pending' },
    ],
    notesEn: [
      'External-share status stays DRAFT until pricing tolerance is validated by an LOI or paid pilot.',
      'PDF, HTML & revocable share-link export included.',
    ],
    notesNl: [
      'Deelstatus blijft DRAFT totdat prijsbereidheid door een LOI of betaalde pilot is bewezen.',
      'Inclusief PDF, HTML en intrekbare deellinks voor adviseurs.',
    ],
  },
  {
    id: 'blueprint',
    icon: Building2,
    tabEn: 'Formation & Equity Blueprint',
    tabNl: 'Rechtsvorm & Aandelenblauwdruk',
    badge: 'TOOLKIT · NL / EU FORMATION',
    titleEn: '2 Co-Founders — BV vs VOF & 48-Month Vesting',
    titleNl: '2 Oprichters — BV vs VOF & 48-Maanden Vesting',
    metrics: [
      { labelEn: 'Recommended Entity', labelNl: 'Aanbevolen Rechtsvorm', value: 'BV (Liability protection + equity split)' },
      { labelEn: 'Co-Founder Split', labelNl: 'Aandelenverdeling', value: '54% Tech IP / 46% Commercial + Cash' },
      { labelEn: 'Vesting Schedule', labelNl: 'Vestingschema', value: '48 months · 1-year cliff (25% at mo 12)' },
    ],
    notesEn: [
      'Includes step-by-step KvK / notary / UBO checklist and 24-month burn projection.',
      'Zero extra AI credits required for formation & unit-economics simulators.',
    ],
    notesNl: [
      'Inclusief stap-voor-stap KvK-, notaris- en UBO-checklist + 24-maands cashflow.',
      'Geen extra AI-credits nodig voor rechtsvorm- en runway-simulators.',
    ],
  },
];

export default function SampleDeliverablesShowcase({ locale = 'en' }) {
  const isNl = locale === 'nl';
  const [selectedId, setSelectedId] = useState('readiness');
  const active = SAMPLES.find((item) => item.id === selectedId) || SAMPLES[0];

  return (
    <section
      aria-labelledby="sample-deliverables-heading"
      className="border-t border-sky-400/20 bg-[#060a13] py-20 text-slate-100"
    >
      <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <div className="mb-10 max-w-3xl">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-cyan-300">
            {isNl ? 'Voorbeeldresultaten' : 'Sample deliverables'}
          </p>
          <h2 id="sample-deliverables-heading" className="mt-2 text-3xl font-bold tracking-tight text-white sm:text-4xl">
            {isNl
              ? 'Wat je concreet in handen krijgt.'
              : 'See the exact venture documents you walk away with.'}
          </h2>
          <p className="mt-3 text-base leading-7 text-slate-300">
            {isNl
              ? 'Geanonimiseerde voorbeelden uit het platform — elk document scheidt harde klantfeiten scherp van aannames.'
              : 'Anonymized examples from the workspace — every document separates verified customer evidence from unproven founder assumptions.'}
          </p>
        </div>

        <div className="mb-6 flex flex-wrap gap-2" role="tablist" aria-label={isNl ? 'Voorbeeldcategorieën' : 'Sample categories'}>
          {SAMPLES.map((sample) => {
            const Icon = sample.icon;
            const selected = sample.id === active.id;
            return (
              <button
                key={sample.id}
                type="button"
                role="tab"
                aria-selected={selected}
                onClick={() => setSelectedId(sample.id)}
                className={`inline-flex items-center gap-2 rounded-lg border px-4 py-2 text-sm font-medium transition ${
                  selected
                    ? 'border-cyan-400/50 bg-cyan-400/15 text-white'
                    : 'border-white/10 bg-white/[0.03] text-slate-300 hover:bg-white/[0.06]'
                }`}
              >
                <Icon className="h-4 w-4 text-cyan-300" aria-hidden="true" />
                {isNl ? sample.tabNl : sample.tabEn}
              </button>
            );
          })}
        </div>

        <div className="rounded-2xl border border-sky-400/20 bg-[#0c1426] p-6 shadow-2xl shadow-black/40">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 pb-4">
            <h3 className="text-lg font-semibold text-white">{isNl ? active.titleNl : active.titleEn}</h3>
            <span className="rounded-full border border-cyan-400/30 bg-cyan-400/10 px-3 py-1 font-mono text-xs text-cyan-200">
              {active.badge}
            </span>
          </div>

          <div className="mt-5 grid gap-4 md:grid-cols-3">
            {active.metrics.map((metric) => (
              <div key={metric.labelEn} className="rounded-xl border border-white/10 bg-white/[0.03] p-4">
                <div className="text-xs text-slate-400">{isNl ? metric.labelNl : metric.labelEn}</div>
                <div className="mt-1.5 text-sm font-semibold text-white">{metric.value}</div>
              </div>
            ))}
          </div>

          <ul className="mt-5 space-y-2 border-t border-white/10 pt-4 text-sm text-slate-300">
            {(isNl ? active.notesNl : active.notesEn).map((note) => (
              <li key={note} className="flex items-start gap-2">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-300" aria-hidden="true" />
                <span>{note}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}
