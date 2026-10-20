import { useState } from 'react'
import { secureUuid } from '../../lib/secureUuid.js'
import { goalDraftView } from '../../lib/goalDraft'
import { GoalSources } from './GoalSources'

const inputStyle = 'mt-1 w-full min-w-0 rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground focus:border-primary disabled:opacity-50'
const buttonStyle = 'rounded-lg border border-border px-3 py-2 text-sm text-primary disabled:opacity-50'
const categories = ['strategic', 'operational', 'financial', 'customer', 'product', 'impact', 'capability']
const names = {
  needs_input: 'Details needed', decision_triggered: 'Decision condition reported', review_due: 'Review due',
  needs_evidence: 'Current evidence needed', overdue: 'Target date passed', dependency_blocked: 'Prerequisite unresolved',
  reported_target_reached: 'Reported target reached', in_progress: 'In progress',
  timing_review: 'Result dated after the target date; review timing',
}

function Field({ goal, field, label, options, type = 'text', onChange }) {
  const id = `goal-${goal.id}-${field}`
  return <div className="min-w-0">
    <label htmlFor={id} className="text-xs font-medium text-foreground">{label}</label>
    {options ? <select id={id} value={goal[field] ?? ''} className={inputStyle} onChange={event => onChange(field, event.target.value)}>
      <option value="">Choose…</option>{options.map(option => <option key={option.value ?? option} value={option.value ?? option}>{option.label ?? option}</option>)}
    </select> : <input id={id} type={type} maxLength={2000} value={goal[field] ?? ''} className={inputStyle} onChange={event => onChange(field, event.target.value)} />}
  </div>
}

export default function VentureGoals({ value, onChange, disabled, components = [] }) {
  const [selectedId, setSelectedId] = useState(null)
  const { register, rawGoals, goals, tradeOffRule, needsRepair } = goalDraftView(value)
  const goal = goals.find(item => item.id === selectedId) || goals[0]
  const update = (field, answer) => onChange({ ...register, goals: rawGoals.map(item => item?.id === goal.id ? { ...item, [field]: answer } : item) })
  const add = () => {
    const id = secureUuid()
    onChange({ ...register, goals: [...rawGoals, { id, title: '', owner: '', category: 'strategic', horizon: 'next_stage',
      priority: 'medium', kind: 'metric', direction: 'at_least', milestone_status: 'pending', decision_signal: 'none',
      dependencies: [], components: [], evidence_links: [] }] })
    setSelectedId(id)
  }
  const field = (name, label, options, type) => <Field goal={goal} field={name} label={label} options={options} type={type} onChange={update} />
  return <fieldset disabled={disabled} className="min-w-0 space-y-5 border-t border-border pt-5" data-testid="goal-register">
    <legend className="text-base font-semibold">Goals and decision conditions</legend>
    <p className="text-xs leading-relaxed text-muted-foreground">Work on one goal at a time. Start with the result and owner; incomplete goals can be saved. Add observations when available.</p>
    {needsRepair && <p role="alert" className="text-sm text-amber-800">Some saved goal details need repair. Invalid values are shown empty; editing another field does not remove them. Saved records remain unchanged until a valid draft is saved.</p>}
    {goals.length > 0 && <div className="text-xs text-foreground"><label htmlFor="goal-work-selection">Goal to work on</label>
      <select id="goal-work-selection" value={goal.id} onChange={event => setSelectedId(event.target.value)} className={inputStyle}>
        {goals.map((item, index) => <option key={item.id} value={item.id}>{item.title || `Untitled goal ${index + 1}`}</option>)}
      </select>
    </div>}
    <button type="button" disabled={rawGoals.length >= 50 || (register.goals != null && !Array.isArray(register.goals))} className={buttonStyle} onClick={add}>Add goal</button>
    <p className="text-xs text-muted-foreground">{goals.length} of 50 goals</p>
    {goal && <div className="space-y-5">
      <div className="grid min-w-0 gap-4 sm:grid-cols-2">
        {field('title', 'Goal title')}{field('owner', 'Goal owner')}
        {field('category', 'Goal area', categories)}
        {field('horizon', 'Time horizon', [{ value: 'long_term', label: 'Long-term ambition' }, { value: 'next_stage', label: 'Next venture stage' }, { value: 'current_cycle', label: 'Current work cycle' }])}
        {field('priority', 'Priority', ['high', 'medium', 'low'])}
        {field('kind', 'Measure progress with', [{ value: 'metric', label: 'A measurable target' }, { value: 'milestone', label: 'A dated milestone' }])}
        {field('target_date', 'Target date', null, 'date')}{field('review_on', 'Review date', null, 'date')}
      </div>
      {field('measurement_scope', 'Measurement scope')}
      <p className="text-xs text-muted-foreground">Define what is counted, who or what is included, the period and collection method. Compare observations only when these match.</p>
      {goal.kind === 'metric' ? <div className="grid min-w-0 gap-4 sm:grid-cols-2">
        {field('unit', 'Unit')}{field('direction', 'Desired direction', [{ value: 'at_least', label: 'At least the target' }, { value: 'at_most', label: 'At most the target' }])}
        {field('baseline', 'Baseline')}{field('target', 'Target')}{field('actual', 'Latest observation')}
      </div> : <div className="grid min-w-0 gap-4 sm:grid-cols-2">
        {field('milestone_status', 'Milestone status', [{ value: 'pending', label: 'Not yet complete' }, { value: 'done', label: 'Reported complete' }])}
        {field('completed_on', 'Completed on', null, 'date')}
      </div>}
      <div className="grid min-w-0 gap-4 sm:grid-cols-2">{field('observed_on', 'Observed on', null, 'date')}{field('source_reference', 'Observation reference')}</div>
      <details className="space-y-4 border-y border-border py-4">
        <summary className="cursor-pointer text-sm font-semibold text-primary">Decision conditions and connections</summary>
        {field('success_criteria', 'Success criteria')}{field('failure_criteria', 'Failure criteria')}
        {field('continue_when', 'Continue when')}{field('pivot_when', 'Pivot when')}{field('stop_when', 'Stop when')}
        {field('decision_signal', 'Condition reported now', [{ value: 'none', label: 'None reported' }, { value: 'continue', label: 'Review whether to continue' }, { value: 'pivot', label: 'Review a change of direction' }, { value: 'stop', label: 'Review whether to stop' }])}
        {goal.decision_signal !== 'none' && field('signal_reason', 'Why this condition is triggered')}
        <p className="text-xs text-muted-foreground">Reporting a condition requests a decision. It does not automatically stop or change your venture.</p>
        <fieldset className="space-y-2"><legend className="mb-2 text-xs font-semibold">Goals that must be resolved first</legend>
          {goals.filter(item => item.id !== goal.id).map(item => <label key={item.id} className="flex gap-2 text-xs">
            <input type="checkbox" checked={(goal.dependencies || []).includes(item.id)} onChange={event => update('dependencies', event.target.checked ? [...(goal.dependencies || []), item.id] : goal.dependencies.filter(id => id !== item.id))} />{item.title || 'Untitled goal'}
          </label>)}
          {goals.length < 2 && <p className="text-xs text-muted-foreground">Add another goal to define a prerequisite.</p>}
        </fieldset>
        <label className="block text-xs text-foreground">Connected venture components
          <select multiple value={goal.components || []} className={inputStyle} size={5} onChange={event => update('components', Array.from(event.target.selectedOptions, option => option.value))}>
            {components.map(component => <option key={component.id} value={component.id}>{component.title}</option>)}
          </select>
        </label>
      </details>
      <GoalSources key={goal.id} links={(goal.evidence_links || []).filter(link => link && Number.isSafeInteger(link.id) && typeof link.basis === 'string')} disabled={disabled} onChange={links => update('evidence_links', links)} />
      <details className="text-xs text-muted-foreground"><summary className="cursor-pointer">Remove this goal from the draft</summary>
        <p className="my-2">Existing saved history is retained. Dependent goals must be updated first.</p>
        <button type="button" className={buttonStyle} disabled={needsRepair || goals.some(item => item.dependencies.includes(goal.id))} onClick={() => onChange({ ...register, goals: rawGoals.filter(item => item?.id !== goal.id) })}>Remove selected goal</button>
      </details>
    </div>}
    <label className="block text-xs text-foreground">When priorities conflict
      <textarea rows={2} maxLength={2000} value={tradeOffRule} className={inputStyle} onChange={event => onChange({ ...register, trade_off_rule: event.target.value })} />
    </label>
  </fieldset>
}

export function GoalReview({ review }) {
  if (!review || !Array.isArray(review.goals)) return null
  return <section data-testid="goal-review" className="space-y-4 rounded-xl border border-border p-5 [overflow-wrap:anywhere]">
    <h3 className="text-sm font-semibold">Your goal review</h3>
    <p className="text-xs text-muted-foreground">Evaluated {review.evaluated_on}. Reported results, not independent verification or permission to launch.</p>
    {review.goals.map(goal => <article key={goal.id} className="min-w-0 space-y-2 border-t border-border pt-3">
      <h4 className="break-words text-sm font-semibold">{goal.title || 'Untitled goal'}</h4>
      <p className="text-xs text-muted-foreground">{goal.owner || 'Owner needed'} · target {goal.target_date || 'date needed'}</p>
      <p className="text-xs text-amber-800">{names[goal.state] || 'Review needed'}</p>
      {goal.deviation != null && <p className="text-sm">Actual minus target: {goal.deviation} {goal.deviation_unit}</p>}
      {(goal.issues || []).slice(1).map(issue => <p key={issue} className="text-xs text-amber-800">{names[issue] || 'Review needed'}</p>)}
      {goal.decision_signal !== 'none' && <p className="text-xs text-amber-800">Reported condition: {goal.decision_signal}. {goal.signal_reason}</p>}
      {goal.blocked_by?.length > 0 && <p className="text-xs text-muted-foreground">Awaiting: {goal.blocked_by.map(id => review.goals.find(item => item.id === id)?.title || id).join(', ')}</p>}
      {Object.entries(goal.field_errors || {}).map(([key, message]) => <p key={key} className="text-xs text-amber-800">{key.replaceAll('_', ' ')}: {message}</p>)}
    </article>)}
    <p className="text-xs text-muted-foreground">Trade-off rule: {review.trade_off_rule || 'Not yet recorded'}</p>
  </section>
}
