import { useState } from 'react'
import LoadedModule from './LoadedModule'
import { goalsModule } from './builderModules'
import VentureDiscovery from './VentureDiscovery'
import { useI18n } from '../../contexts/I18nContext'

const inputStyle = 'mt-2 w-full min-w-0 rounded-lg border border-border bg-background px-3 py-2.5 text-sm text-foreground outline-none placeholder:text-muted-foreground focus:border-primary/60 focus:ring-2 focus:ring-primary/10'

function Answer({ input, value, disabled, onChange }) {
  return <label className="block min-w-0">
    <span className="text-sm font-medium text-foreground">{input.label}{input.required && <span className="ml-1 text-amber-800">*</span>}</span>
    {input.options ? <select className={inputStyle} disabled={disabled} value={value ?? ''} onChange={event => onChange(input.key, event.target.value)}>
      <option value="">Choose the actual design</option>
      {input.options.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
    </select> : <textarea rows={input.key.includes('process') || input.key.includes('evidence') ? 4 : 2}
      disabled={disabled} value={value ?? ''} onChange={event => onChange(input.key, event.target.value)}
      placeholder="Write the current best answer…" className={`${inputStyle} resize-y`} />}
  </label>
}

export default function VentureAnalysisInputs({ inputs, values, disabled, onChange, components }) {
  const { locale } = useI18n()
  const scenario = inputs.filter(input => input.group === 'economic_scenario')
  const optional = inputs.filter(input => input.group === 'observed_test')
  const [open, setOpen] = useState(() => optional.some(input => Boolean(values[input.key])))
  const renderInput = input => input.kind === 'goal_register'
    ? <LoadedModule key={input.key} resource={goalsModule} testId="goals-module">{({ default: VentureGoals }) => <VentureGoals value={values[input.key]} disabled={disabled} components={components} onChange={value => onChange(input.key, value)} />}</LoadedModule>
    : input.kind === 'discovery_register' ? <VentureDiscovery key={input.key} input={input} value={values[input.key]} disabled={disabled} onChange={value => onChange(input.key, value)} />
      : <Answer key={input.key} input={input} value={values[input.key]} disabled={disabled} onChange={onChange} />
  return <div className="mt-5 space-y-5">
    {inputs.filter(input => input.group !== 'observed_test' && input.group !== 'economic_scenario' && !(scenario.length && input.key === 'economic_register')).map(renderInput)}
    {!!scenario.length && <section data-testid="economic-scenario-inputs" className="rounded-xl border border-border p-4 space-y-5">
      <h3 className="text-sm font-semibold text-primary">{locale === 'nl' ? 'Optionele maandberekening' : 'Optional monthly calculation'}</h3>
      <p className="text-sm text-muted-foreground">{locale === 'nl' ? 'Vul alle zes scenariogegevens in om te rekenen, of laat ze allemaal leeg om alleen economische afspraken vast te leggen. Deze verwachte aantallen en kosten zijn aannames, geen waargenomen omzet of kasontvangsten. Beschreven afspraken hieronder worden niet automatisch in deze berekening toegepast.' : 'Complete all six scenario inputs to calculate, or leave all six blank to record only economic arrangements. These expected quantities and costs are assumptions, not observed revenue or cash receipts. The arrangements below are not applied automatically to this calculation.'}</p>
      {scenario.map(renderInput)}
    </section>}
    {!!scenario.length && inputs.filter(input => input.key === 'economic_register').map(renderInput)}
    {optional.length > 0 && <details open={open} onToggle={event => setOpen(event.currentTarget.open)} className="border-t border-border pt-5">
      <summary className="cursor-pointer text-sm font-semibold text-primary">Review a completed test (optional)</summary>
      <p className="mt-3 text-xs leading-relaxed text-muted-foreground">Use this only for a completed test with a countable desired outcome. Interviews, documents and future experiments can stay in your ordinary component notes. Complete all six details to review a result; leave all six empty to skip this analysis.</p>
      <p className="mt-3 text-xs leading-relaxed text-muted-foreground">Choose the fixed random and independent design only if observations were randomly sampled, each outcome was independent, and the target, sample size and stopping rule were fixed before seeing results. Otherwise choose exploratory or unsure.</p>
      <div className="mt-5 space-y-5">{optional.map(input => <Answer key={input.key} input={input} value={values[input.key]} disabled={disabled} onChange={onChange} />)}</div>
    </details>}
  </div>
}
