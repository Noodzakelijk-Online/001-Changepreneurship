import { economicScenarioView } from '../../lib/economicScenario'
const LABELS = {
  contribution_per_unit: ['Contribution per unit', 'Bijdrage per eenheid'], monthly_revenue: ['Monthly revenue', 'Maandomzet'], monthly_variable_cost: ['Monthly variable cost', 'Variabele maandkosten'], monthly_operating_result: ['Monthly operating result', 'Operationeel maandresultaat'], minimum_whole_units_to_cover_costs: ['Minimum whole units to cover stated costs', 'Minimaal aantal hele eenheden om de opgegeven kosten te dekken'],
  unit_label: ['Unit description', 'Omschrijving van de eenheid'], currency: ['Scenario currency', 'Valuta van het scenario'], price_per_unit: ['Price per unit', 'Prijs per eenheid'], variable_cost_per_unit: ['Variable cost per unit', 'Variabele kosten per eenheid'], monthly_fixed_cost: ['Monthly fixed cost', 'Vaste maandkosten'], monthly_sales_units: ['Expected monthly units', 'Verwachte eenheden per maand'],
}
const COPY = {
  en: { title: 'Calculated monthly scenario', intro: 'This calculation uses only the six scenario inputs. Narrative prices, discounts, taxes, grants and payment terms are not applied automatically. It is separate from the arrangements and their evidence.', unsafe: 'The calculation response could not be read safely. No figures are displayed from this response; your draft remains unchanged.', not_provided: 'No monthly scenario provided. You can save economic arrangements without a calculation.', needs_input: 'The monthly calculation needs complete, valid scenario inputs.', needs_review: 'The arithmetic raises a question for review; it does not validate the venture.', ready_for_review: 'The arithmetic is ready to review; its assumptions are not verified.', correct: 'Check this scenario input',
    metrics: 'Your decision metrics', scope: 'Amounts in', unit: 'One unit', noSolution: 'No positive-volume solution at these inputs', notes: 'Calculation assumptions and limits' },
  nl: { title: 'Berekend maandscenario', intro: 'Deze berekening gebruikt alleen de zes scenario-invoeren. Prijzen, kortingen, belastingen, subsidies en betaalvoorwaarden uit beschrijvingen worden niet automatisch toegepast. De berekening staat los van de afspraken en hun onderbouwing.', unsafe: 'Het berekeningsantwoord kon niet veilig worden gelezen. Uit dit antwoord worden geen cijfers getoond; je concept is ongewijzigd.', not_provided: 'Geen maandscenario ingevuld. Je kunt economische afspraken zonder berekening opslaan.', needs_input: 'De maandberekening vraagt volledige, geldige scenario-invoer.', needs_review: 'De berekening roept een vraag voor beoordeling op; ze valideert de onderneming niet.', ready_for_review: 'De berekening is klaar om te beoordelen; de aannames zijn niet geverifieerd.', correct: 'Controleer deze scenario-invoer',
    metrics: 'Cijfers voor je beslissing', scope: 'Bedragen in', unit: 'Eén eenheid', noSolution: 'Geen oplossing met een positief volume bij deze invoer', notes: 'Aannames en beperkingen van de berekening' },
}
export default function EconomicScenarioReview({ result, locale }) {
  const index = locale === 'nl' ? 1 : 0
  const copy = COPY[index ? 'nl' : 'en']
  const view = economicScenarioView(result)
  const review = result.scenario_review
  if (!view.valid) return <section data-testid="economic-scenario-review"><p role="alert">{copy.unsafe}</p></section>
  return <section className="cp-builder-result-section" data-testid="economic-scenario-review"><h4>{copy.title}</h4><p>{copy.intro}</p>
    {review && !view.suppressed && <><p>{copy[review.status]}</p>{review.decision && <p>{review.decision}</p>}{Object.keys(review.field_errors).map(key => <p key={key}>{copy.correct}: {LABELS[key][index]}.</p>)}</>}
    {review?.status === 'needs_recalculation' && <p>{index ? 'De scenario-invoer is gewijzigd. Bereken het component opnieuw om nieuwe cijfers te krijgen.' : 'The scenario inputs changed. Compose the component again to calculate new figures.'}</p>}
    {view.suppressed && <p>{index ? 'De cijfers worden niet getoond zolang de gemeenschappelijke componentcontext onvolledig is.' : 'Figures are withheld while the common component context is incomplete.'}</p>}
    {!!view.entries.length && <div data-testid="economic-scenario-metrics"><h5>{copy.metrics}</h5><p>{copy.scope}: {result.scenario_currency}. {copy.unit}: {result.scenario_unit}.</p><dl className="cp-builder-metrics">{view.entries.map(([key, value]) => <div key={key}><dt>{LABELS[key][index]}</dt><dd>{value ?? copy.noSolution}</dd></div>)}</dl></div>}
    {!view.suppressed && !!review?.analysis_notes.length && <details><summary>{copy.notes}</summary><ul>{review.analysis_notes.map((note, index) => <li key={`${index}-${note}`}>{note}</li>)}</ul></details>}
  </section>
}
