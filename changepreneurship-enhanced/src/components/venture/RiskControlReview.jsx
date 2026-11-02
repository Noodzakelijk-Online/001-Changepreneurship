import { isRiskControlResult } from '../../lib/riskControlReview.js'
import { StrategyDependencyReview } from './StrategyDependencyLinks.jsx'

const copy = {
  en:{title:'Risk review summary',intro:'This reflects what was entered. It is not a quantified risk assessment, audit, compliance decision or proof that a control works.',invalid:'The summary could not be displayed safely.',not_provided:'Not provided',needs_input:'Needs input',needs_review:'Needs review',defined:'Risk and scope described',consequences:'Possible consequences described',controls:'Existing controls described',response:'Response or fallback described',report:'Reported observation',review:'Review due',source:'Source status',next:'Next step',yesNo:['Yes','Not yet'],boundary:'No likelihood or impact score was calculated. Control effectiveness, compliance and risk acceptance were not verified or authorized.'},
  nl:{title:'Overzicht risicobeoordeling',intro:'Dit geeft weer wat is ingevuld. Het is geen gekwantificeerde risicoanalyse, audit, nalevingsbesluit of bewijs dat een maatregel werkt.',invalid:'Het overzicht kan niet veilig worden getoond.',not_provided:'Niet opgegeven',needs_input:'Invoer nodig',needs_review:'Te beoordelen',defined:'Risico en scope beschreven',consequences:'Mogelijke gevolgen beschreven',controls:'Bestaande maatregelen beschreven',response:'Reactie of terugvaloptie beschreven',report:'Gemelde waarneming',review:'Beoordeling nodig',source:'Bronstatus',next:'Volgende stap',yesNo:['Ja','Nog niet'],boundary:'Er is geen kans- of impactscore berekend. Werking van maatregelen en naleving zijn niet geverifieerd; risicoacceptatie is niet geautoriseerd.'},
}
const source = {current:{en:'Available and current',nl:'Beschikbaar en actueel'},unlinked:{en:'No source linked',nl:'Geen bron gekoppeld'},changed:{en:'Source changed',nl:'Bron gewijzigd'},expired:{en:'Source expired',nl:'Bron verlopen'},unavailable:{en:'Unavailable',nl:'Niet beschikbaar'},weak:{en:'Needs review',nl:'Te beoordelen'},needs_review:{en:'Needs review',nl:'Te beoordelen'}}
const fieldErrorCopy = {
  title:{en:'Add a working name for this risk.',nl:'Geef dit risico een werknaam.'},
  risk_statement:{en:'Describe the uncertainty being reported.',nl:'Beschrijf de onzekerheid waarover wordt gerapporteerd.'},
  affected_scope:{en:'State which venture activity, objective or group is in scope.',nl:'Geef aan welke activiteit, doelstelling of groep binnen de scope valt.'},
  observed_condition:{en:'Describe what was reportedly observed, separately from the risk plan.',nl:'Beschrijf wat volgens de melding is waargenomen, los van het risicoplan.'},
  finding:{en:'Choose the reported finding for this observation.',nl:'Kies de gemelde bevinding bij deze waarneming.'},
  observed_on:{en:'Date the reported observation; it cannot be in the future.',nl:'Dateer de gemelde waarneming; de datum kan niet in de toekomst liggen.'},
  finding_reason:{en:'Explain what the report supports and what remains uncertain.',nl:'Leg uit wat de melding ondersteunt en wat onzeker blijft.'},
  review_on:{en:'Set a review date that does not precede the reported observation.',nl:'Plan een beoordelingsdatum die niet vóór de gemelde waarneming ligt.'},
}

export default function RiskControlReview({ review, locale, issueLabels = {} }) {
  const language = locale === 'nl' ? 'nl' : 'en'
  if (!isRiskControlResult(review)) return <section className="cp-discovery-review" data-testid="risk-control-review"><p role="alert">{copy[language].invalid}</p></section>
  return <section className="cp-discovery-review" data-testid="risk-control-review"><h3>{copy[language].title}</h3><p>{copy[language].intro}</p>
    {review.items.map(row => { const data = row.risk_control_review
      return <details key={row.id} data-testid={`risk-control-review-${row.id}`}><summary>{row.title || copy[language].not_provided} — {copy[language][data.status]}</summary>
        <ul>{[['defined',data.risk_defined],['consequences',data.consequences_described],['controls',data.controls_described],['response',data.response_described],['report',data.reported_observation],['review',data.review_due]].map(([key,value]) => <li key={key}>{copy[language][key]}: {copy[language].yesNo[value ? 0 : 1]}</li>)}
          {data.observation_on && <li>{language === 'nl' ? 'Datum waarneming' : 'Observation date'}: {data.observation_on}</li>}{data.review_on && <li>{language === 'nl' ? 'Herzieningsdatum' : 'Review date'}: {data.review_on}</li>}
          <li>{copy[language].source}: {source[data.source_review.evidence_status]?.[language] || copy[language].needs_review}</li></ul>
        {!!row.issues?.length && <section><h4>{language === 'nl' ? 'Aandachtspunten' : 'Items to review'}</h4><ul>{row.issues.map(issue => <li key={issue}>{issueLabels[issue]?.[language === 'nl' ? 1 : 0] || issue.replaceAll('_',' ')}</li>)}</ul></section>}
        {!!Object.keys(row.field_errors || {}).length && <ul>{Object.entries(row.field_errors).map(([field,message]) => <li key={field}>{field.replaceAll('_',' ')}: {fieldErrorCopy[field]?.[language] || message}</li>)}</ul>}
        <p>{copy[language].boundary}</p><StrategyDependencyReview value={row.dependency_review} locale={locale} context="risk_control_audit" />
        <h4>{copy[language].next}</h4><p>{row.next_action}</p>
      </details>
    })}
  </section>
}
