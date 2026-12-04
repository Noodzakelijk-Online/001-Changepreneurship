import { Link } from 'react-router'
import { ArrowUpRight, FileCheck2, Layers } from 'lucide-react'
import { useI18n } from '../../contexts/I18nContext.jsx'
import { useVentureState } from '../../contexts/VentureStateContext.jsx'
import { journeyStages, presentJourneyStage } from '../../lib/journeyPresentation.js'

/** Read-only orientation beside the editor. Completion remains server-owned. */
export default function AssessmentContextPanel({ phaseNumber, answered, total, wholeAssessment = false }) {
  const { locale } = useI18n()
  const { phaseGates } = useVentureState()
  const nl = locale === 'nl'
  const stage = journeyStages[phaseNumber - 1]
  if (!stage) return null
  const item = presentJourneyStage(stage, phaseGates, locale)
  return <aside className="cp-assessment-context" aria-label={nl ? 'Assessmentcontext' : 'Assessment context'}>
    <header><span className="cp-eyebrow">{nl ? 'CONTEXT' : 'CONTEXT'}</span><span className="cp-context-code">A{String(phaseNumber).padStart(2, '0')}</span></header>
    <h3>{nl ? 'Wat je hier opbouwt' : 'What you are building'}</h3>
    <p>{item.outcome}</p>
    <div className="cp-context-answer-count"><strong>{answered}<small> / {total}</small></strong><span>{wholeAssessment ? (nl ? 'antwoorden in dit assessment' : 'answers in this assessment') : (nl ? 'antwoorden in dit onderdeel' : 'answers in this section')}</span><progress max={Math.max(total, 1)} value={answered} aria-label={nl ? 'Ingevulde antwoorden' : 'Answers entered'} /></div>
    <div className="cp-context-status"><span>{nl ? 'Assessmentstatus' : 'Assessment status'}</span><strong>{item.statusLabel}</strong><p>{nl ? 'Ingevulde antwoorden zijn nog geen gevalideerd resultaat.' : 'Entered answers are not a validated result.'}</p></div>
    <h3>{nl ? 'Verder in je werkruimte' : 'Elsewhere in your workspace'}</h3>
    <Link to="/venture-builder"><Layers size={17} aria-hidden="true" /><span>{nl ? 'Venturecomponenten' : 'Venture components'}</span><ArrowUpRight size={15} aria-hidden="true" /></Link>
    <Link to="/evidence-ledger"><FileCheck2 size={17} aria-hidden="true" /><span>{nl ? 'Bewijsregister' : 'Evidence ledger'}</span><ArrowUpRight size={15} aria-hidden="true" /></Link>
  </aside>
}
