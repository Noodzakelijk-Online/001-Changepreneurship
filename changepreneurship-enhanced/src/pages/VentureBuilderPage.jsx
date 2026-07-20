import { useEffect, useMemo, useState } from 'react'
import {
  AlertTriangle, ArrowRight, CheckCircle2, ClipboardCheck, Loader2, Sparkles, WandSparkles,
} from 'lucide-react'
import apiService from '../services/api'

function ResultPanel({ result }) {
  if (!result) {
    return <div className="rounded-xl border border-white/8 bg-white/[0.02] p-5 text-sm leading-relaxed text-slate-500">Use the current facts and assumptions about your venture. Changepreneurship will connect the dots in the background and return the clearest next action.</div>
  }
  const needsInput = result.status === 'needs_input'
  return <div className="space-y-4" data-testid="venture-builder-result">
    <section className={`rounded-xl border p-5 ${needsInput ? 'border-amber-500/25 bg-amber-500/5' : 'border-emerald-500/25 bg-emerald-500/5'}`}>
      <div className="flex items-start gap-3">
        {needsInput ? <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-400" /> : <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-400" />}
        <div><p className={`text-xs font-bold uppercase tracking-wider ${needsInput ? 'text-amber-300' : 'text-emerald-300'}`}>{needsInput ? 'A few inputs are still needed' : 'Ready to review'}</p><p className="mt-2 text-sm leading-relaxed text-slate-200">{result.decision}</p></div>
      </div>
      {result.missing_inputs?.length > 0 && <div className="mt-4 border-t border-amber-500/15 pt-3"><p className="text-xs font-semibold text-amber-100">Add these before deciding</p><ul className="mt-2 space-y-1 text-xs text-slate-400">{result.missing_inputs.map((input) => <li key={input}>• {input}</li>)}</ul></div>}
    </section>

    {result.calculated_metrics && <section className="rounded-xl border border-white/8 bg-white/[0.02] p-5"><p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">Your decision metrics</p><div className="mt-3 grid gap-3 sm:grid-cols-2">{Object.entries(result.calculated_metrics).filter(([, value]) => value !== null && value !== undefined).map(([key, value]) => <div key={key} className="rounded-lg border border-white/6 bg-[#0a0a0f] px-3 py-2.5"><p className="text-[10px] uppercase tracking-wide text-slate-600">{key.replace(/_/g, ' ')}</p><p className="mt-1 text-sm font-semibold text-white">{typeof value === 'number' ? value.toLocaleString() : value}</p></div>)}</div></section>}

    <section className="rounded-xl border border-indigo-500/25 bg-indigo-500/5 p-5"><p className="text-[10px] font-bold uppercase tracking-wider text-indigo-300">Your next action</p><p className="mt-2 text-sm font-semibold text-white">{result.action_card?.title}</p><p className="mt-1 text-xs leading-relaxed text-slate-400">{result.action_card?.why_now}</p></section>
    <section className="rounded-xl border border-white/8 bg-white/[0.02] p-5"><p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">How to move it forward</p><ol className="mt-3 space-y-3">{(result.build_steps || []).map((step, index) => <li key={step} className="flex gap-3 text-sm text-slate-300"><span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-white/5 text-[10px] text-slate-400">{index + 1}</span>{step}</li>)}</ol></section>
    <section className="rounded-xl border border-white/8 bg-white/[0.02] p-5"><p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">What to validate</p><p className="mt-2 text-sm leading-relaxed text-slate-300">{result.evidence_request}</p></section>
  </div>
}

export default function VentureBuilderPage() {
  const [catalogue, setCatalogue] = useState(null)
  const [selectedId, setSelectedId] = useState(null)
  const [selectedDomain, setSelectedDomain] = useState(null)
  const [values, setValues] = useState({})
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(true)
  const [building, setBuilding] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    let live = true
    apiService.get('/v1/venture-builder/components').then((response) => {
      if (!live) return
      if (response.success) {
        setCatalogue(response.data)
        setSelectedId(response.data.components?.[0]?.id || null)
        setSelectedDomain(response.data.components?.[0]?.phase || null)
        setValues(response.data.components?.[0]?.draft_inputs || {})
      }
      else setError(response.error || 'Could not load Venture Builder.')
      setLoading(false)
    })
    return () => { live = false }
  }, [])

  const selected = useMemo(() => catalogue?.components?.find((component) => component.id === selectedId) || null, [catalogue, selectedId])
  const domains = useMemo(() => [...new Set((catalogue?.components || []).map((component) => component.phase))], [catalogue])
  const visibleComponents = useMemo(() => (catalogue?.components || []).filter((component) => component.phase === selectedDomain), [catalogue, selectedDomain])
  const selectComponent = (component) => { setSelectedId(component.id); setSelectedDomain(component.phase); setValues(component.draft_inputs || {}); setResult(null); setError(null) }
  const buildComponent = async (event) => {
    event.preventDefault()
    if (!selected) return
    setBuilding(true); setError(null)
    const response = await apiService.post(`/v1/venture-builder/components/${selected.id}/compose`, { inputs: values })
    if (response.success) {
      setResult(response.data)
      setCatalogue((current) => current ? { ...current, components: current.components.map((component) => component.id === selected.id ? response.data.component : component) } : current)
    }
    else setError(response.error || 'Could not build this component.')
    setBuilding(false)
  }

  if (loading) return <div className="flex min-h-screen items-center justify-center bg-[#0a0a0f] text-sm text-slate-500"><Loader2 className="mr-2 h-4 w-4 animate-spin" />Loading Venture Builder…</div>
  if (error && !selected) return <div className="p-8 text-sm text-red-300">{error}</div>

  return <div className="min-h-screen bg-[#0a0a0f] text-white" data-testid="venture-builder-page"><div className="mx-auto w-full max-w-[1500px] px-4 py-8 sm:px-6 xl:px-8">
    <header className="mb-8 border-b border-white/7 pb-6"><div className="mb-3 flex items-center gap-2 text-emerald-300"><WandSparkles className="h-5 w-5" /><span className="text-xs font-bold uppercase tracking-[0.16em]">Venture Builder</span></div><div className="flex flex-col gap-5 xl:flex-row xl:items-end xl:justify-between"><div className="max-w-3xl"><h1 className="text-3xl font-semibold tracking-tight">Build the next component your venture needs.</h1><p className="mt-3 text-sm leading-relaxed text-slate-400">Stay with the bigger picture. Tell Changepreneurship what you know today; it handles the complexity in the background and guides you to a defensible decision.</p></div><div className="grid grid-cols-2 gap-3 text-xs"><div className="rounded-lg border border-white/8 bg-white/[0.02] px-3 py-2.5"><p className="text-slate-600">Connected areas</p><p className="mt-1 font-semibold text-white">{catalogue?.summary?.total || 44}</p></div><div className="rounded-lg border border-indigo-500/20 bg-indigo-500/5 px-3 py-2.5"><p className="text-indigo-300">Focus now</p><p className="mt-1 font-semibold text-white">One area at a time</p></div></div></div></header>
    <div className="grid gap-6 xl:grid-cols-[280px_minmax(0,1fr)_360px]">
      <aside className="rounded-xl border border-white/8 bg-white/[0.015] p-3 xl:sticky xl:top-5 xl:h-[calc(100vh-4rem)] xl:overflow-y-auto"><p className="px-2 pb-2 text-[10px] font-bold uppercase tracking-wider text-slate-600">Explore one area at a time</p><div className="flex gap-1 overflow-x-auto pb-3 xl:block xl:space-y-1 xl:overflow-visible">{domains.map((domain) => <button key={domain} onClick={() => setSelectedDomain(domain)} className={`shrink-0 rounded-lg px-3 py-2 text-left text-xs transition-colors xl:block xl:w-full ${domain === selectedDomain ? 'bg-white/[0.07] text-white' : 'text-slate-500 hover:bg-white/[0.04] hover:text-slate-200'}`}>{domain}</button>)}</div><div className="border-t border-white/7 pt-3"><p className="px-2 pb-2 text-[10px] font-bold uppercase tracking-wider text-slate-600">{selectedDomain}</p><div className="space-y-1">{visibleComponents.map((component) => <button key={component.id} onClick={() => selectComponent(component)} className={`w-full rounded-lg px-3 py-3 text-left transition-colors ${component.id === selectedId ? 'bg-indigo-500/15 text-white ring-1 ring-inset ring-indigo-500/30' : 'text-slate-400 hover:bg-white/[0.04] hover:text-slate-200'}`}><span className="block text-sm font-medium">{component.title}</span><span className={`mt-1 block text-[11px] ${component.state?.maturity_level === 'unknown' ? 'text-slate-600' : 'text-emerald-400/80'}`}>{component.state?.maturity_level === 'unknown' ? 'Needs definition' : component.state?.maturity_level || 'Needs definition'}</span></button>)}</div></div></aside>
      <main className="min-w-0">{selected && <><section className="rounded-xl border border-white/8 bg-white/[0.02] p-5 sm:p-6"><div className="flex items-start justify-between gap-4"><div><p className="text-xs font-semibold uppercase tracking-wider text-indigo-300">{selected.phase}</p><h2 className="mt-2 text-2xl font-semibold">{selected.title}</h2><p className="mt-3 max-w-2xl text-sm leading-relaxed text-slate-400">{selected.outcome}</p></div><ClipboardCheck className="h-6 w-6 shrink-0 text-slate-600" /></div></section>
        <form onSubmit={buildComponent} className="mt-6 rounded-xl border border-white/8 bg-white/[0.02] p-5 sm:p-6"><div className="flex items-center gap-2"><Sparkles className="h-4 w-4 text-emerald-300" /><h3 className="text-base font-semibold">Your decision inputs</h3></div><p className="mt-1 text-xs text-slate-500">Write the current best answer. It is okay not to know everything yet.</p><div className="mt-5 space-y-5">{selected.inputs.map((input) => <label key={input.key} className="block"><span className="text-sm font-medium text-slate-200">{input.label}{input.required && <span className="ml-1 text-amber-300">*</span>}</span><textarea rows={input.key.includes('process') || input.key.includes('evidence') ? 4 : 2} value={values[input.key] || ''} onChange={(event) => setValues((current) => ({ ...current, [input.key]: event.target.value }))} placeholder="Write the current best answer…" className="mt-2 w-full resize-y rounded-lg border border-white/10 bg-[#0a0a0f] px-3 py-2.5 text-sm text-white outline-none placeholder:text-slate-700 focus:border-indigo-500/60 focus:ring-2 focus:ring-indigo-500/10" /></label>)}</div>{error && <p className="mt-4 text-sm text-red-300">{error}</p>}<button type="submit" disabled={building} className="mt-6 inline-flex items-center gap-2 rounded-lg bg-indigo-500 px-4 py-2.5 text-sm font-semibold transition-colors hover:bg-indigo-400 disabled:cursor-not-allowed disabled:opacity-60">{building ? <Loader2 className="h-4 w-4 animate-spin" /> : <WandSparkles className="h-4 w-4" />}Build this component <ArrowRight className="h-4 w-4" /></button></form></>}</main>
      <aside><ResultPanel result={result} /></aside>
    </div>
  </div></div>
}
