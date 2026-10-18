import { MARKET_AMOUNTS, MARKET_CONTEXT, MARKET_RATIOS, MARKET_UNITS, isMarketEstimateReview, marketEstimateView, updateMarketEstimate, visibleMarketContext } from '../../lib/marketEstimate'

const COPY = {
  en: { title: 'Comparable market-size estimates', hint: 'Use the same population, geography, period and unit for all three amounts. Their comparability is your stated assumption, not verified fact. Estimates are not actual demand, sales or forecasts.',
    repair: 'This saved estimate contains unreadable or unsupported data. It has been retained unchanged; repair it before editing or removing this record.', invalid: 'Use amounts from 0 to 1,000,000,000,000,000, with at most six decimal places. Enter a dot for decimals, no separators or exponents, and no leading zeros except 0 or 0.x. Currency must be three uppercase letters and is only used with monetary amounts.',
    unit: 'What is being counted?', unknown: 'Not established', people: 'People', organisations: 'Organisations', transactions: 'Transactions', currency: 'Currency', geography: 'Shared geographic area', period: 'Shared time period', population: 'Shared population and boundaries', source: 'Source for the estimates', method: 'How the estimates were made', assumptions: 'Assumptions and limits',
    tam: 'Total potential market', sam: 'Market you can serve', som: 'Market realistically within reach', review: 'Recorded market-size estimates', unsafe: 'The estimate review could not be read safely. Refresh before relying on these figures.', not_provided: 'No structured estimate supplied', needs_input: 'Estimate needs more information', needs_review: 'Estimate requires review', ratios: 'Ratios of your declared estimates — not measured market share', sam_of_tam_percent: 'Serviceable portion of the total', som_of_sam_percent: 'Reachable portion of the serviceable market', som_of_tam_percent: 'Reachable portion of the total', unavailable: 'Not calculated', missing: 'Missing estimate context or amounts', },
  nl: { title: 'Vergelijkbare schattingen van marktomvang', hint: 'Gebruik voor alle drie bedragen of aantallen dezelfde populatie, regio, periode en eenheid. Die vergelijkbaarheid is jouw aanname, geen vastgesteld feit. Schattingen zijn geen daadwerkelijke vraag, verkoop of prognose.',
    repair: 'Deze opgeslagen schatting bevat onleesbare of niet-ondersteunde gegevens. Die zijn ongewijzigd bewaard; herstel ze voordat je dit dossier wijzigt of verwijdert.', invalid: 'Gebruik aantallen of bedragen van 0 tot 1.000.000.000.000.000, met maximaal zes cijfers achter de decimale punt. Voer geen scheidingstekens of exponenten in en geen voorloopnullen, behalve 0 of 0.x. Valuta bestaat uit drie hoofdletters en hoort alleen bij geldbedragen.',
    unit: 'Wat wordt geteld?', unknown: 'Niet vastgesteld', people: 'Personen', organisations: 'Organisaties', transactions: 'Transacties', currency: 'Valuta', geography: 'Gedeeld geografisch gebied', period: 'Gedeelde periode', population: 'Gedeelde populatie en afbakening', source: 'Bron voor de schattingen', method: 'Hoe de schattingen zijn gemaakt', assumptions: 'Aannames en beperkingen',
    tam: 'Totale potentiële markt', sam: 'Markt die je kunt bedienen', som: 'Markt die realistisch binnen bereik ligt', review: 'Vastgelegde schattingen van marktomvang', unsafe: 'De beoordeling van de schatting kon niet veilig worden gelezen. Vernieuw voordat je op deze cijfers vertrouwt.', not_provided: 'Geen gestructureerde schatting opgegeven', needs_input: 'Schatting vraagt meer informatie', needs_review: 'Schatting vraagt herbeoordeling', ratios: 'Verhoudingen van je opgegeven schattingen — geen gemeten marktaandeel', sam_of_tam_percent: 'Bedienbaar deel van het totaal', som_of_sam_percent: 'Bereikbaar deel van de bedienbare markt', som_of_tam_percent: 'Bereikbaar deel van het totaal', unavailable: 'Niet berekend', missing: 'Ontbrekende context of aantallen', },
}
export default function MarketEstimateEditor({ value, onChange, locale, disabled }) {
  const copy = COPY[locale === 'nl' ? 'nl' : 'en']
  const { estimate, needsRepair, invalidFields } = marketEstimateView(value)
  const change = (key, answer) => onChange(updateMarketEstimate(value, key, answer))
  return <fieldset className="cp-market-estimate" data-testid="market-estimate" disabled={disabled || needsRepair}>
    <legend>{copy.title}</legend><p>{copy.hint}</p>
    {needsRepair && <p role="alert">{copy.repair}</p>}
    {!!invalidFields.length && <p role="alert">{copy.invalid}</p>}
    <label className="cp-discovery-field"><span>{copy.unit}</span><select data-testid="market-estimate-unit" value={estimate.unit} onChange={event => change('unit', event.target.value)}>{MARKET_UNITS.map(unit => <option key={unit} value={unit}>{copy[unit]}</option>)}</select></label>
    <div className="cp-discovery-fields">{visibleMarketContext(estimate).map(key => <label className="cp-discovery-field" key={key}><span>{copy[key]}</span><textarea rows={2} maxLength={2000} data-testid={`market-estimate-${key}`} aria-invalid={invalidFields.includes(key)} value={estimate[key]} onChange={event => change(key, event.target.value)} /></label>)}</div>
    <div className="cp-market-estimate-amounts">{MARKET_AMOUNTS.map(key => <label className="cp-discovery-field" key={key}><span>{copy[key]}</span><input type="text" inputMode="decimal" maxLength={40} data-testid={`market-estimate-${key}`} aria-invalid={invalidFields.includes(key)} value={estimate[key]} onChange={event => change(key, event.target.value)} /></label>)}</div>
  </fieldset>
}
export function MarketEstimateReview({ value, locale }) {
  const copy = COPY[locale === 'nl' ? 'nl' : 'en']
  if (!isMarketEstimateReview(value)) return <p role="alert">{copy.unsafe}</p>
  return <section className="cp-market-estimate-review" data-testid="market-estimate-review"><h4>{copy.review}</h4><p>{copy.hint}</p><p>{copy[value.status]}</p>
    {value.status !== 'not_provided' && <><dl>{['unit', ...MARKET_CONTEXT].filter(key => value.context[key]).map(key => <div key={key}><dt>{copy[key]}</dt><dd>{key === 'unit' ? copy[value.context[key]] : value.context[key]}</dd></div>)}{MARKET_AMOUNTS.map(key => <div key={key}><dt>{copy[key]}</dt><dd>{value.values[key] || copy.unavailable}</dd></div>)}</dl>
      <h5>{copy.ratios}</h5><dl>{MARKET_RATIOS.map(key => <div key={key}><dt>{copy[key]}</dt><dd>{value.ratios[key] === null ? copy.unavailable : `${value.ratios[key]}%`}</dd></div>)}</dl>
      {!!value.missing_fields.length && <p>{copy.missing}: {value.missing_fields.map(key => copy[key]).join(', ')}</p>}</>}
  </section>
}
