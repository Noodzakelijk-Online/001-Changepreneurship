import { isPerformanceLearningResult } from '../../lib/performanceLearningReview.js'
import { StrategyDependencyReview } from './StrategyDependencyLinks.jsx'

const copy = {
  en:{ title:'Measure and learning summary', intro:'This reflects what was entered. It is not an independent verification, impact evaluation or success score.', invalid:'The summary could not be displayed safely.', not_provided:'Not provided', needs_input:'Needs input', needs_review:'Needs review', purpose:'Decision question described', measure:'Measure defined', report:'Reported observation', date:'Observation date', review:'Review date', source:'Source status', next:'Next step', boundary:'Reported change does not establish causality or verified impact. No individual performance is assessed and no decision is authorized.' },
  nl:{ title:'Overzicht maatstaven en leren', intro:'Dit geeft weer wat is ingevuld. Het is geen onafhankelijke verificatie, impactevaluatie of succes-score.', invalid:'Het overzicht kan niet veilig worden getoond.', not_provided:'Niet opgegeven', needs_input:'Invoer nodig', needs_review:'Te beoordelen', purpose:'Beslisvraag beschreven', measure:'Maatstaf gedefinieerd', report:'Gemelde waarneming', date:'Datum waarneming', review:'Beoordelingsdatum', source:'Bronstatus', next:'Volgende stap', boundary:'Een gemelde verandering bewijst geen causaliteit of geverifieerde impact. Er worden geen individuele prestaties beoordeeld en geen besluiten geautoriseerd.' },
}
const yesNo = { en:['Yes','Not yet'], nl:['Ja','Nog niet'] }
const sourceStatus = { current:{en:'Available and current',nl:'Beschikbaar en actueel'}, unlinked:{en:'No source linked',nl:'Geen bron gekoppeld'}, changed:{en:'Source changed',nl:'Bron gewijzigd'}, expired:{en:'Source expired',nl:'Bron verlopen'}, unavailable:{en:'Unavailable',nl:'Niet beschikbaar'}, weak:{en:'Needs review',nl:'Te beoordelen'}, needs_review:{en:'Needs review',nl:'Te beoordelen'} }
const fieldErrorCopy = {
  title:{en:'Add a working name for this measure.',nl:'Geef deze maatstaf een werknaam.'},
  decision_question:{en:'State the decision question this measure should inform.',nl:'Beschrijf de beslisvraag waarop deze maatstaf antwoord moet geven.'},
  indicator_name:{en:'Name the measure used for this report.',nl:'Noem de maatstaf waarop deze melding is gebaseerd.'},
  operational_definition:{en:'Describe what counts as an observation.',nl:'Beschrijf wat als waarneming telt.'},
  data_source:{en:'Name the source of this reported observation.',nl:'Noem de bron van deze gemelde waarneming.'},
  observed_on:{en:'Date this reported observation; it cannot be in the future.',nl:'Dateer deze gemelde waarneming; de datum kan niet in de toekomst liggen.'},
  finding_reason:{en:'Explain what the report means and what remains uncertain.',nl:'Leg uit wat de melding betekent en wat onzeker blijft.'},
  review_on:{en:'Set a review date that does not precede the observation.',nl:'Plan een beoordelingsdatum die niet vóór de waarneming ligt.'},
}

export default function PerformanceLearningReview({ review, locale, issueLabels = {} }) {
  const language = locale === 'nl' ? 'nl' : 'en'
  if (!isPerformanceLearningResult(review)) return <section className="cp-discovery-review" data-testid="performance-learning-review"><p role="alert">{copy[language].invalid}</p></section>
  return <section className="cp-discovery-review" data-testid="performance-learning-review"><h3>{copy[language].title}</h3><p>{copy[language].intro}</p>
    {review.items.map(row => { const data = row.performance_learning_review
      return <details key={row.id} data-testid={`performance-learning-review-${row.id}`}><summary>{row.title || copy[language].not_provided} — {copy[language][data.status]}</summary>
        <ul><li>{copy[language].purpose}: {yesNo[language][data.purpose_defined ? 0 : 1]}</li><li>{copy[language].measure}: {yesNo[language][data.measure_defined ? 0 : 1]}</li><li>{copy[language].report}: {yesNo[language][data.reported_observation ? 0 : 1]}</li>
          {data.observation_on && <li>{copy[language].date}: {data.observation_on}</li>}{data.review_on && <li>{copy[language].review}: {data.review_on}</li>}
          <li>{copy[language].source}: {sourceStatus[data.source_review.evidence_status]?.[language] || copy[language].needs_review}</li></ul>
        {!!row.issues?.length && <section><h4>{language === 'nl' ? 'Aandachtspunten' : 'Items to review'}</h4><ul>{row.issues.map(issue => <li key={issue}>{issueLabels[issue]?.[language === 'nl' ? 1 : 0] || issue.replaceAll('_',' ')}</li>)}</ul></section>}
        {!!Object.keys(row.field_errors || {}).length && <ul>{Object.entries(row.field_errors).map(([field,message]) => <li key={field}>{field.replaceAll('_',' ')}: {fieldErrorCopy[field]?.[language] || message}</li>)}</ul>}
        <p>{copy[language].boundary}</p><StrategyDependencyReview value={row.dependency_review} locale={locale} context="performance_learning" />
        <h4>{copy[language].next}</h4><p>{row.next_action}</p>
      </details>
    })}
  </section>
}
