/**
 * StartupToolkitPage — Interactive Venture Formation, Equity & Runway Suite
 * =========================================================================
 * Empowers the entrepreneur capable of starting a startup with:
 * 1. Legal Entity & KvK Formation Engine (Eenmanszaak vs BV vs VOF vs Stichting)
 * 2. Co-Founder Equity Split & 4-Year Vesting Simulator (1-year cliff, contribution weights)
 * 3. Cash Runway, Burn Rate & Unit Economics Simulator (CAC, LTV, 24-month projection)
 * 4. VOS Operational Contacts & Launch Task Management
 */
import React, { useState, useEffect, useCallback } from 'react'
import {
  Building2, Users, DollarSign, CheckSquare, ArrowRight, ShieldCheck,
  TrendingUp, AlertTriangle, CheckCircle2, RefreshCw, Plus, Trash2,
  Calendar, Clock, FileText, ChevronRight, Sparkles, Scale, Info, ExternalLink
} from 'lucide-react'
import apiService from '../services/api'
import { useI18n } from '../contexts/I18nContext'
import StichtingAnbiPanel from '../components/venture/StichtingAnbiPanel.jsx'

const TABS = [
  { id: 'entity', labelEn: 'Legal Entity & KvK', labelNl: 'Rechtsvorm & KvK', icon: Building2 },
  { id: 'equity', labelEn: 'Equity & Vesting', labelNl: 'Aandelen & Vesting', icon: Users },
  { id: 'runway', labelEn: 'Runway & Unit Economics', labelNl: 'Runway & Financiën', icon: DollarSign },
  { id: 'tasks', labelEn: 'VOS Contacts & Tasks', labelNl: 'VOS Contacten & Taken', icon: CheckSquare },
]

export default function StartupToolkitPage() {
  const { locale } = useI18n()
  const isNl = locale === 'nl'

  const [activeTab, setActiveTab] = useState('entity')
  const [loading, setLoading] = useState(false)
  const [toastMessage, setToastMessage] = useState('')
  const [journeyPrefill, setJourneyPrefill] = useState(null)

  const showToast = (msg) => {
    setToastMessage(msg)
    setTimeout(() => setToastMessage(''), 4000)
  }

  useEffect(() => {
    let active = true
    apiService.get('/v1/journey/context')
      .then(res => {
        if (!active) return
        const prefill = res?.data?.startup_tools_prefill || res?.startup_tools_prefill || null
        if (prefill) setJourneyPrefill(prefill)
      })
      .catch(() => null)
    return () => { active = false }
  }, [])

  // --------------------------------------------------------------------------
  // Tab 1: Legal Entity Selection State (Commercial & Dutch Stichting/ANBI)
  // --------------------------------------------------------------------------
  const [entityTrack, setEntityTrack] = useState('COMMERCIAL')
  const [legalForm, setLegalForm] = useState('bv')
  const [commercialSnapshot, setCommercialSnapshot] = useState({
    legal_form: 'bv',
    seeking_equity_funding: false,
    social_impact_priority: false,
  })
  const [stichtingFormState, setStichtingFormState] = useState({
    legal_form: 'stichting_anbi',
    board_members: [
      { role: 'voorzitter', name: '', independent: true, is_family_related: false, receives_salary: false },
      { role: 'secretaris', name: '', independent: true, is_family_related: false, receives_salary: false },
      { role: 'penningmeester', name: '', independent: true, is_family_related: false, receives_salary: false },
    ],
    single_person_majority_control: false,
    uitkeringsverbod_confirmed: true,
    has_liquidation_anbi_clause: true,
    has_beleidsplan: true,
    has_publication_url: false,
    integrity_declaration_confirmed: true,
    publication_url: '',
    rsin: '',
  })
  const [stichtingBudgetForm, setStichtingBudgetForm] = useState({
    municipal_subsidy_eur: 25000,
    oranje_fonds_eur: 15000,
    vsbfonds_eur: 10000,
    rvo_grant_eur: 0,
    philanthropic_grants_eur: 5000,
    private_donations_eur: 5000,
    algemeen_nut_program_eur: 55000,
    fundraising_cost_eur: 2500,
    governance_overhead_eur: 2500,
    cash_reserve_eur: 12000,
    target_beneficiaries_count: 250,
    estimated_social_value_eur: 150000,
  })
  const [stichtingExportState, setStichtingExportState] = useState({
    branding: 'NO_BRANDING',
    brandName: '',
    beleidsplanDoc: null,
    beleidsplanMarkdown: '',
  })
  const [entityForm, setEntityForm] = useState({
    founder_count: 1,
    projected_annual_profit_eur: 65000,
    liability_risk: 'MEDIUM',
    seeking_equity_funding: false,
    social_impact_priority: false,
    entity_track: 'COMMERCIAL',
    legal_form: 'bv',
  })
  const [entityResult, setEntityResult] = useState(null)
  const [completedSteps, setCompletedSteps] = useState({})

  useEffect(() => {
    let active = true
    apiService.get('/v1/venture/formation-checklist')
      .then((res) => {
        if (!active) return
        const payload = res?.data ?? res
        if (payload?.persisted_entity_track === 'STICHTING') {
          setEntityTrack('STICHTING')
          const nextForm = payload.persisted_legal_form || 'stichting_anbi'
          setLegalForm(nextForm)
          setStichtingFormState((prev) => ({ ...prev, legal_form: nextForm }))
          setEntityForm((prev) => ({
            ...prev,
            entity_track: 'STICHTING',
            legal_form: nextForm,
            social_impact_priority: true,
            seeking_equity_funding: false,
          }))
        } else if (payload?.persisted_legal_form) {
          setLegalForm(payload.persisted_legal_form)
          setCommercialSnapshot((prev) => ({ ...prev, legal_form: payload.persisted_legal_form }))
        }
      })
      .catch(() => null)
    return () => { active = false }
  }, [])

  const handleTrackSwitch = (nextTrack, explicitLegalForm = null) => {
    if (entityTrack === 'COMMERCIAL' && nextTrack === 'STICHTING') {
      setCommercialSnapshot({
        legal_form: legalForm === 'stichting' || legalForm === 'stichting_anbi' ? 'bv' : legalForm,
        seeking_equity_funding: entityForm.seeking_equity_funding,
        social_impact_priority: entityForm.social_impact_priority,
      })
    }

    const resolvedForm = explicitLegalForm || (
      nextTrack === 'STICHTING'
        ? (stichtingFormState.legal_form || 'stichting_anbi')
        : (commercialSnapshot.legal_form || 'bv')
    )

    setEntityTrack(nextTrack)
    setLegalForm(resolvedForm)
    if (nextTrack === 'STICHTING') {
      setStichtingFormState((prev) => ({ ...prev, legal_form: resolvedForm }))
    } else {
      setCommercialSnapshot((prev) => ({ ...prev, legal_form: resolvedForm }))
    }

    setEntityForm((prev) => ({
      ...prev,
      entity_track: nextTrack,
      legal_form: resolvedForm,
      social_impact_priority: nextTrack === 'STICHTING' ? true : commercialSnapshot.social_impact_priority,
      seeking_equity_funding: nextTrack === 'STICHTING' ? false : commercialSnapshot.seeking_equity_funding,
      for_profit: nextTrack !== 'STICHTING',
      persist_track: true,
    }))
  }

  const handleLegalFormChange = (nextForm) => {
    const nextTrack = (nextForm === 'stichting' || nextForm === 'stichting_anbi') ? 'STICHTING' : 'COMMERCIAL'
    handleTrackSwitch(nextTrack, nextForm)
  }

  const evaluateEntity = useCallback(async () => {
    try {
      setLoading(true)
      const checklistQuery = entityTrack === 'STICHTING'
        ? `/v1/venture/formation-checklist?entity=${encodeURIComponent(legalForm.toUpperCase())}`
        : '/v1/venture/formation-checklist'
      const [res, checklistRes] = await Promise.all([
        apiService.post('/v1/venture/legal-entity-recommendation', entityForm),
        apiService.get(checklistQuery).catch(() => null),
        apiService.post('/v1/export/audience', {
          target: entityTrack === 'STICHTING' ? 'GRANT_PROPOSAL' : 'BANK_BUSINESS_PLAN',
          format: 'json',
        }).catch(() => null),
      ])
      const resPayload = res?.data ?? res
      const checklistPayload = checklistRes?.data ?? checklistRes
      setEntityResult(
        checklistPayload?.checklist && !resPayload?.formation_checklist
          ? { ...resPayload, formation_checklist: checklistPayload.checklist }
          : resPayload
      )
    } catch (err) {
      console.error('Failed to evaluate legal entity', err)
    } finally {
      setLoading(false)
    }
  }, [entityForm, entityTrack, legalForm])

  useEffect(() => {
    evaluateEntity()
  }, [evaluateEntity])

  const toggleStep = (stepId) => {
    setCompletedSteps(prev => ({
      ...prev,
      [stepId]: !prev[stepId],
    }))
  }

  // --------------------------------------------------------------------------
  // Tab 2: Co-Founder Equity & Vesting State
  // --------------------------------------------------------------------------
  const [founders, setFounders] = useState([
    {
      id: 'founder_1',
      name: 'Founder 1 (Technical & Product)',
      role_title: 'CTO / Product Lead',
      hours_per_week: 40,
      cash_invested_eur: 5000,
      originator_of_idea: true,
      technical_ip_creator: true,
      domain_experience_years: 5,
      has_relevant_network: false,
      full_time_commitment: true,
    },
    {
      id: 'founder_2',
      name: 'Founder 2 (Commercial & Ops)',
      role_title: 'CEO / Business Lead',
      hours_per_week: 40,
      cash_invested_eur: 15000,
      originator_of_idea: false,
      technical_ip_creator: false,
      domain_experience_years: 4,
      has_relevant_network: true,
      full_time_commitment: true,
    },
  ])
  const [equityResult, setEquityResult] = useState(null)

  const calculateEquity = useCallback(async () => {
    try {
      setLoading(true)
      const res = await apiService.post('/v1/venture/equity-split', { founders })
      setEquityResult(res)
    } catch (err) {
      console.error('Failed to calculate equity', err)
    } finally {
      setLoading(false)
    }
  }, [founders])

  useEffect(() => {
    calculateEquity()
  }, [calculateEquity])

  const addFounder = () => {
    const num = founders.length + 1
    setFounders(prev => [
      ...prev,
      {
        id: `founder_${num}`,
        name: `Co-Founder ${num}`,
        role_title: 'Domain Specialist',
        hours_per_week: 30,
        cash_invested_eur: 2000,
        originator_of_idea: false,
        technical_ip_creator: false,
        domain_experience_years: 3,
        has_relevant_network: false,
        full_time_commitment: false,
      },
    ])
  }

  const removeFounder = (id) => {
    if (founders.length <= 1) return
    setFounders(prev => prev.filter(f => f.id !== id))
  }

  const updateFounder = (id, field, value) => {
    setFounders(prev => prev.map(f => f.id === id ? { ...f, [field]: value } : f))
  }

  // --------------------------------------------------------------------------
  // Tab 3: Runway & Unit Economics Simulation State
  // --------------------------------------------------------------------------
  const [runwayForm, setRunwayForm] = useState({
    current_cash_reserve_eur: 50000,
    monthly_fixed_costs_eur: 4500,
    monthly_variable_costs_eur: 1500,
    monthly_revenue_eur: 2500,
    monthly_mrr_growth_percent: 8,
    cac_acquisition_cost_eur: 180,
    arpu_monthly_revenue_per_customer_eur: 59,
    gross_margin_percent: 80,
    monthly_churn_rate_percent: 3.5,
  })
  const [runwayResult, setRunwayResult] = useState(null)
  const [syncingRunway, setSyncingRunway] = useState(false)

  useEffect(() => {
    let active = true
    apiService.get('/v1/user/runway')
      .then((res) => {
        const d = res?.data ?? res
        if (!active || !d || d.current_savings == null || d.monthly_expenses == null) return
        setRunwayForm(prev => ({
          ...prev,
          current_cash_reserve_eur: Number(d.current_savings) || prev.current_cash_reserve_eur,
          monthly_fixed_costs_eur: Math.max(0, Number(d.monthly_expenses) - prev.monthly_variable_costs_eur) || prev.monthly_fixed_costs_eur,
          monthly_revenue_eur: d.has_income === false ? 0 : prev.monthly_revenue_eur,
        }))
      })
      .catch(() => null)
    return () => { active = false }
  }, [])

  const syncCanonicalRunway = async () => {
    try {
      setSyncingRunway(true)
      const totalExpenses = Math.max(1, Number(runwayForm.monthly_fixed_costs_eur || 0) + Number(runwayForm.monthly_variable_costs_eur || 0))
      const res = await apiService.request('/v1/user/runway', {
        method: 'PATCH',
        body: JSON.stringify({
          current_savings: Math.max(0, Number(runwayForm.current_cash_reserve_eur || 0)),
          monthly_expenses: totalExpenses,
          has_income: Number(runwayForm.monthly_revenue_eur || 0) > 0,
        }),
      })
      if (res?.success) {
        showToast(isNl ? 'Runway gesynchroniseerd met je venture-dossier!' : 'Synced canonical venture runway!')
      } else {
        showToast(res?.error || (isNl ? 'Rond eerst Fase 1 af om runway op te slaan.' : 'Complete Phase 1 first to enable canonical runway sync.'))
      }
    } catch {
      showToast(isNl ? 'Runway synchronisatie mislukt' : 'Failed to sync canonical runway')
    } finally {
      setSyncingRunway(false)
    }
  }

  const simulateRunway = useCallback(async () => {
    try {
      setLoading(true)
      const [res, growthRes] = await Promise.all([
        apiService.post('/v1/venture/unit-economics-simulator', runwayForm),
        apiService.post('/v1/venture/growth-strategy-simulator', {
          current_arr_eur: runwayForm.monthly_revenue_eur * 12,
          yoy_growth_rate_percent: runwayForm.monthly_mrr_growth_percent * 12,
          runway_months: 12,
          gross_margin_percent: runwayForm.gross_margin_percent,
        }).catch(() => null),
      ])
      setRunwayResult(growthRes?.strategy ? { ...res, growth_strategy: growthRes.strategy } : res)
    } catch (err) {
      console.error('Failed to simulate runway', err)
    } finally {
      setLoading(false)
    }
  }, [runwayForm])

  useEffect(() => {
    simulateRunway()
  }, [simulateRunway])

  // --------------------------------------------------------------------------
  // Tab 4: VOS Operational Contacts & Tasks State
  // --------------------------------------------------------------------------
  const [contacts, setContacts] = useState([])
  const [tasks, setTasks] = useState([])
  const [newContactName, setNewContactName] = useState('')
  const [newContactType, setNewContactType] = useState('CUSTOMER')
  const [newContactEmail, setNewContactEmail] = useState('')
  const [newTaskTitle, setNewTaskTitle] = useState('')
  const [newTaskPriority, setNewTaskPriority] = useState(3)

  const loadVosData = useCallback(async () => {
    try {
      const target = 'INVESTOR_PITCH_DECK'
      const [cRes, tRes] = await Promise.all([
        apiService.get('/v1/vos/contacts').catch(() => null),
        apiService.get('/v1/vos/tasks').catch(() => null),
        apiService.get(`/v1/export/audience/${target}?format=json`).catch(() => null),
      ])
      if (cRes?.contacts) setContacts(cRes.contacts)
      if (tRes?.tasks) setTasks(tRes.tasks)
    } catch (err) {
      console.error('Failed to load VOS data', err)
    }
  }, [])

  useEffect(() => {
    loadVosData()
  }, [loadVosData])

  const handleCreateContact = async (e) => {
    e.preventDefault()
    if (!newContactName.trim()) return
    try {
      const res = await apiService.post('/v1/vos/contacts', {
        name: newContactName,
        contact_type: newContactType,
        email: newContactEmail || undefined,
      })
      if (res?.contact) {
        setContacts(prev => [res.contact, ...prev])
        await apiService.post('/v1/vos/outreach', {
          contact_id: res.contact.id,
          channel: 'EMAIL',
          status: 'PLANNED',
          subject: `Validation interview: ${res.contact.name}`,
        }).catch(() => null)
        setNewContactName('')
        setNewContactEmail('')
        showToast(isNl ? 'Contact succesvol toegevoegd!' : 'Contact added successfully!')
      }
    } catch (_err) {
      showToast(isNl ? 'Fout bij opslaan contact' : 'Failed to save contact')
    }
  }

  const handleCreateTask = async (e) => {
    e.preventDefault()
    if (!newTaskTitle.trim()) return
    try {
      const res = await apiService.post('/v1/vos/tasks', {
        title: newTaskTitle,
        priority: Number(newTaskPriority),
        task_type: 'MANUAL_EXECUTION',
      })
      if (res?.task) {
        setTasks(prev => [res.task, ...prev])
        setNewTaskTitle('')
        showToast(isNl ? 'Taak succesvol aangemaakt!' : 'Task created successfully!')
      }
    } catch (_err) {
      showToast(isNl ? 'Fout bij opslaan taak' : 'Failed to save task')
    }
  }

  const handleToggleTaskStatus = async (task) => {
    const nextStatus = task.status === 'COMPLETED' ? 'PROPOSED' : 'COMPLETED'
    try {
      const res = await apiService.patch(`/v1/vos/tasks/${task.id}`, { status: nextStatus })
      if (res?.task) {
        setTasks(prev => prev.map(t => t.id === task.id ? res.task : t))
      }
    } catch (_err) {
      showToast(isNl ? 'Fout bij bijwerken taakstatus' : 'Failed to update task status')
    }
  }

  const applyJourneyPrefill = () => {
    if (!journeyPrefill) {
      showToast(isNl ? 'Nog geen Fase 1–7 antwoorden gevonden om te laden.' : 'No Phase 1–7 journey answers available yet.')
      return
    }
    const form = journeyPrefill.startup_formation || {}
    const eq = journeyPrefill.equity_split || {}
    const ue = journeyPrefill.unit_economics || {}
    const regulatedSectors = new Set([
      'health_wellness_care',
      'finance_insurance_accounting_fintech',
      'legal_compliance_governance',
      'biotech_life_sciences',
      'energy_cleantech_utilities',
    ])

    setEntityForm(prev => ({
      ...prev,
      founder_count: eq.has_technical_cofounder ? Math.max(prev.founder_count, 2) : prev.founder_count,
      seeking_equity_funding: typeof form.funding_strategy === 'string' && /(equity|vc|angel|seed|investor)/i.test(form.funding_strategy)
        ? true
        : prev.seeking_equity_funding,
      liability_risk: (form.has_non_compete || form.employer_ip_risk || regulatedSectors.has(form.sector_family))
        ? 'HIGH'
        : prev.liability_risk,
      social_impact_priority: typeof form.sector_family === 'string' && /(social|impact|nonprofit|stichting|climate|education)/i.test(form.sector_family)
        ? true
        : prev.social_impact_priority,
    }))

    setFounders(prev => prev.map((f, idx) => idx !== 0 ? f : ({
      ...f,
      hours_per_week: eq.founder_weekly_hours != null ? Number(eq.founder_weekly_hours) : f.hours_per_week,
      cash_invested_eur: eq.cash_contributed != null ? Number(eq.cash_contributed) : f.cash_invested_eur,
      domain_experience_years: eq.domain_skill_level != null ? Number(eq.domain_skill_level) : f.domain_experience_years,
      full_time_commitment: eq.founder_weekly_hours != null ? Number(eq.founder_weekly_hours) >= 32 : f.full_time_commitment,
    })))

    setRunwayForm(prev => ({
      ...prev,
      current_cash_reserve_eur: ue.cash_on_hand != null ? Number(ue.cash_on_hand) : prev.current_cash_reserve_eur,
      monthly_fixed_costs_eur: ue.monthly_fixed_burn != null ? Number(ue.monthly_fixed_burn) : prev.monthly_fixed_costs_eur,
    }))

    showToast(isNl
      ? 'Gegevens uit Fase 1–7 geladen in Rechtsvorm, Equity & Runway.'
      : 'Loaded Phase 1–7 answers into Legal Entity, Equity & Runway.')
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8 space-y-8" data-testid="startup-toolkit-page">
      {/* Toast Alert */}
      {toastMessage && (
        <div className="fixed bottom-6 right-6 z-50 rounded-xl bg-slate-900 border border-teal-500/30 px-5 py-3 text-sm text-teal-300 shadow-2xl flex items-center gap-3 animate-in fade-in slide-in-from-bottom-3 duration-200">
          <Sparkles className="h-4 w-4 text-teal-400 shrink-0" />
          <span>{toastMessage}</span>
        </div>
      )}

      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-6 pb-6 border-b border-border/60">
        <div>
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-teal-700">
            <span className="inline-block h-2 w-2 rounded-full bg-teal-700 animate-pulse" />
            {isNl ? 'Startup Oprichtingsgereedschap' : 'Venture Launch & Operations Suite'}
          </div>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            {isNl ? 'Ondernemersblauwdruk & Toolkit' : 'Founder Toolkit & Operations'}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {isNl
              ? 'Alles wat een startende ondernemer nodig heeft: rechtsvormkeuze & KvK checklist, eerlijke aandelenverdeling met 4-jaars vesting, runway & cashflow simulator, en operationeel relatie- en taakbeheer.'
              : 'Everything an entrepreneur needs to start a viable company: legal entity & Chamber of Commerce checklist, fair equity split with 4-year vesting, runway & cashflow simulator, and operational VOS management.'}
          </p>
        </div>

        {/* Global Action / Status Indicator */}
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={applyJourneyPrefill}
            className="inline-flex items-center gap-2 rounded-xl border border-primary/30 bg-primary/10 px-4 py-2 text-xs font-semibold text-primary hover:bg-primary/20 transition-colors"
            data-testid="load-journey-prefill-btn"
          >
            <Sparkles className="h-4 w-4 shrink-0" />
            <span>{isNl ? 'Laad uit Fase 1–7' : 'Load from Phases 1–7'}</span>
          </button>
          <div className="flex items-center gap-2 rounded-xl border border-teal-500/20 bg-teal-500/5 px-4 py-2 text-xs text-teal-700 dark:text-teal-300">
            {loading ? <RefreshCw className="h-4 w-4 animate-spin" /> : <ShieldCheck className="h-4 w-4" />}
            <span>{isNl ? 'Blauwdruk Gevalideerd voor Startups' : 'Verified Startup Methodology'}</span>
          </div>
        </div>
      </div>

      {/* Entity Track Switcher: Commercial Venture vs Dutch Stichting & ANBI */}
      <div className="rounded-2xl border border-border bg-card p-4 flex flex-wrap items-center justify-between gap-4" data-testid="entity-track-switcher">
        <div className="space-y-0.5">
          <p className="text-xs font-bold uppercase tracking-wider text-teal-700">
            {isNl ? 'Ondernemingsspoor (Entity Track)' : 'Venture Entity Track'}
          </p>
          <p className="text-xs text-muted-foreground">
            {isNl
              ? 'Kies tussen commerciële rechtsvorm (Eenmanszaak / BV / VOF) of Nederlandse Stichting & ANBI (subsidies, bestuur, beleidsplan).'
              : 'Switch between Commercial Venture (Eenmanszaak / BV / VOF) and Dutch Stichting & ANBI (grants, 3-role bestuur, beleidsplan).'}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            data-testid="track-btn-commercial"
            onClick={() => handleTrackSwitch('COMMERCIAL')}
            className={`rounded-xl px-3.5 py-2 text-xs font-semibold border transition-colors ${
              entityTrack === 'COMMERCIAL'
                ? 'bg-teal-700 text-white border-teal-700'
                : 'bg-background text-foreground border-border hover:bg-muted'
            }`}
          >
            {isNl ? 'Commercieel (BV / EZ / VOF)' : 'Commercial (BV / EZ / VOF)'}
          </button>
          <button
            type="button"
            data-testid="track-btn-stichting"
            onClick={() => handleTrackSwitch('STICHTING')}
            className={`rounded-xl px-3.5 py-2 text-xs font-semibold border transition-colors ${
              entityTrack === 'STICHTING'
                ? 'bg-teal-700 text-white border-teal-700'
                : 'bg-background text-foreground border-border hover:bg-muted'
            }`}
          >
            {isNl ? 'Stichting & ANBI' : 'Dutch Stichting & ANBI'}
          </button>
          <select
            aria-label={isNl ? 'Rechtsvorm' : 'Legal form'}
            value={legalForm}
            onChange={(e) => handleLegalFormChange(e.target.value)}
            className="rounded-xl border border-border bg-background px-3 py-2 text-xs font-semibold text-foreground"
          >
            <option value="eenmanszaak">Eenmanszaak</option>
            <option value="bv">BV (Besloten Vennootschap)</option>
            <option value="vof">VOF (Vennootschap onder Firma)</option>
            <option value="stichting">Stichting (Art. 2:285 BW)</option>
            <option value="stichting_anbi">Stichting + ANBI (Art. 5b AWR)</option>
          </select>
        </div>
      </div>

      {/* Tab Navigation */}
      <div className="flex border-b border-border overflow-x-auto space-x-2">
        {TABS.map((tab) => {
          const Icon = tab.icon
          const isActive = activeTab === tab.id
          let label = isNl ? tab.labelNl : tab.labelEn
          if (entityTrack === 'STICHTING' && tab.id === 'equity') {
            label = isNl ? 'Bestuur & ANBI Beleidsplan' : 'Bestuur & ANBI Beleidsplan'
          } else if (entityTrack === 'STICHTING' && tab.id === 'runway') {
            label = isNl ? 'Subsidies & Algemeen Nut (90%)' : 'Subsidies & Public Benefit (90%)'
          }
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center gap-2 px-4 py-3 border-b-2 text-sm font-medium whitespace-nowrap transition-colors ${
                isActive
                  ? 'border-teal-700 text-teal-700'
                  : 'border-transparent text-muted-foreground hover:text-foreground hover:border-border'
              }`}
            >
              <Icon className="h-4 w-4" />
              <span>{label}</span>
            </button>
          )
        })}
      </div>

      {/* TAB 1: Legal Entity & KvK Formation */}
      {activeTab === 'entity' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Left: Input parameters */}
            <div className="rounded-2xl border border-border bg-card p-6 shadow-sm space-y-4">
              <h2 className="text-base font-bold text-foreground flex items-center gap-2">
                <Building2 className="h-5 w-5 text-teal-700" />
                {isNl ? 'Ondernemingsparameters' : 'Venture Profile Parameters'}
              </h2>
              <p className="text-xs text-muted-foreground">
                {isNl ? 'Pas de parameters aan om de optimale rechtsvorm en KvK-stappen te berekenen.' : 'Adjust criteria to evaluate the optimal corporate vehicle and KvK checklist.'}
              </p>

              <div className="space-y-3 pt-2 text-xs">
                <div>
                  <label className="font-semibold text-foreground block mb-1">
                    {isNl ? 'Aantal Oprichters' : 'Number of Founders'}: {entityForm.founder_count}
                  </label>
                  <input
                    type="range"
                    min="1"
                    max="5"
                    value={entityForm.founder_count}
                    onChange={e => setEntityForm({ ...entityForm, founder_count: Number(e.target.value) })}
                    className="w-full accent-teal-600"
                  />
                </div>

                <div>
                  <label className="font-semibold text-foreground block mb-1">
                    {isNl ? 'Geprojecteerde Jaarwinst (€)' : 'Projected Annual Net Profit (€)'}: €{Number(entityForm.projected_annual_profit_eur).toLocaleString()}
                  </label>
                  <input
                    type="range"
                    min="10000"
                    max="250000"
                    step="5000"
                    value={entityForm.projected_annual_profit_eur}
                    onChange={e => setEntityForm({ ...entityForm, projected_annual_profit_eur: Number(e.target.value) })}
                    className="w-full accent-teal-600"
                  />
                  <span className="text-[10px] text-muted-foreground block mt-0.5">
                    {isNl ? 'BV fiscale omslagpunt ligt rond €80.000–€90.000 winst.' : 'BV tax crossover threshold is around €80k–€90k net profit.'}
                  </span>
                </div>

                <div>
                  <label className="font-semibold text-foreground block mb-1">
                    {isNl ? 'Aansprakelijkheidsrisico' : 'Commercial Liability Risk'}
                  </label>
                  <select
                    value={entityForm.liability_risk}
                    onChange={e => setEntityForm({ ...entityForm, liability_risk: e.target.value })}
                    className="w-full rounded-lg border border-border bg-background p-2 text-xs text-foreground"
                  >
                    <option value="LOW">{isNl ? 'Laag (Diensten / Consultancy / Laag kapitaal)' : 'Low (Services / Consulting / Low Capital)'}</option>
                    <option value="MEDIUM">{isNl ? 'Gemiddeld (B2B SaaS / E-commerce)' : 'Medium (B2B SaaS / E-commerce)'}</option>
                    <option value="HIGH">{isNl ? 'Hoog (Fintech / Medisch / Fysieke producten / Personeel)' : 'High (Fintech / Medical / Physical / Payroll)'}</option>
                  </select>
                </div>

                <div className="pt-2 space-y-2 border-t border-border">
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={entityForm.seeking_equity_funding}
                      onChange={(e) => {
                        const checked = e.target.checked
                        setEntityForm((prev) => ({ ...prev, seeking_equity_funding: checked }))
                        if (entityTrack === 'COMMERCIAL') {
                          setCommercialSnapshot((prev) => ({ ...prev, seeking_equity_funding: checked }))
                        }
                      }}
                      className="rounded border-border accent-teal-600"
                    />
                    <span className="text-foreground">{isNl ? 'Externe investeerders / aandelenfinanciering gewenst' : 'Planning to raise external angel / VC equity'}</span>
                  </label>

                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={entityForm.social_impact_priority}
                      onChange={(e) => {
                        const checked = e.target.checked
                        setEntityForm((prev) => ({ ...prev, social_impact_priority: checked }))
                        if (entityTrack === 'COMMERCIAL') {
                          setCommercialSnapshot((prev) => ({ ...prev, social_impact_priority: checked }))
                        }
                      }}
                      className="rounded border-border accent-teal-600"
                    />
                    <span className="text-foreground">{isNl ? 'Maatschappelijke impact / non-profit prioriteit' : 'Social impact / non-profit priority (Stichting)'}</span>
                  </label>
                </div>
              </div>
            </div>

            {/* Right: Recommendation & Checklist */}
            <div className="lg:col-span-2 space-y-6">
              {entityResult?.recommended_entity && (
                <div className="rounded-2xl border border-teal-500/30 bg-teal-500/[0.04] p-6 space-y-4">
                  <div className="flex items-start justify-between">
                    <div>
                      <span className="text-xs font-semibold uppercase tracking-wider text-teal-700">
                        {isNl ? 'Aanbevolen Rechtsvorm' : 'Recommended Legal Vehicle'}
                      </span>
                      <h2 className="text-xl font-extrabold text-foreground mt-0.5">
                        {entityResult.recommended_entity.name}
                      </h2>
                    </div>
                    <span className="inline-flex items-center gap-1 rounded-full bg-teal-500/20 px-3 py-1 text-xs font-bold text-teal-700">
                      {entityResult.recommended_entity.liability_type}
                    </span>
                  </div>

                  <p className="text-xs text-muted-foreground leading-relaxed">
                    {entityResult.recommended_entity.best_for}
                  </p>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs pt-2">
                    <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-3 space-y-1.5">
                      <span className="font-bold text-emerald-700 flex items-center gap-1">
                        <CheckCircle2 className="h-3.5 w-3.5" /> {isNl ? 'Voordelen' : 'Key Advantages'}
                      </span>
                      <ul className="list-disc list-inside space-y-1 text-muted-foreground">
                        {entityResult.recommended_entity.pros.map((p, i) => <li key={i}>{p}</li>)}
                      </ul>
                    </div>

                    <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-3 space-y-1.5">
                      <span className="font-bold text-amber-800 flex items-center gap-1">
                        <AlertTriangle className="h-3.5 w-3.5" /> {isNl ? 'Aandachtspunten' : 'Key Trade-offs'}
                      </span>
                      <ul className="list-disc list-inside space-y-1 text-muted-foreground">
                        {entityResult.recommended_entity.cons.map((c, i) => <li key={i}>{c}</li>)}
                      </ul>
                    </div>
                  </div>
                </div>
              )}

              {/* Step-by-Step Formation Checklist */}
              {entityResult?.formation_checklist && (
                <div className="rounded-2xl border border-border bg-card p-6 shadow-sm space-y-4">
                  <div className="flex items-center justify-between">
                    <div>
                      <h2 className="text-base font-bold text-foreground">
                        {isNl ? 'KvK Oprichtings- & Registratiechecklist' : 'Step-by-Step Formation & Registration Checklist'}
                      </h2>
                      <p className="text-xs text-muted-foreground">
                        {isNl ? 'Vink de stappen af zodra ze voltooid zijn om uw venture lanceerklaar te maken.' : 'Check off items as completed to ensure fully compliant venture operations.'}
                      </p>
                    </div>
                  </div>

                  <div className="divide-y divide-border">
                    {entityResult.formation_checklist.map((step) => {
                      const isDone = Boolean(completedSteps[step.id])
                      return (
                        <div key={step.id} className="py-3 flex items-start gap-3">
                          <button
                            type="button"
                            onClick={() => toggleStep(step.id)}
                            className={`mt-0.5 rounded p-0.5 transition-colors ${
                              isDone ? 'bg-emerald-600 text-white' : 'border border-border text-transparent hover:border-teal-500'
                            }`}
                          >
                            <CheckCircle2 className="h-4 w-4" />
                          </button>
                          <div className="flex-1">
                            <div className="flex items-center justify-between">
                              <span className={`text-sm font-semibold ${isDone ? 'line-through text-muted-foreground' : 'text-foreground'}`}>
                                {step.title}
                              </span>
                              <span className="text-[11px] font-mono text-muted-foreground">
                                {step.authority} · ~{step.estimated_days}d
                              </span>
                            </div>
                            <p className="text-xs text-muted-foreground mt-0.5">
                              {step.description}
                            </p>
                          </div>
                        </div>
                      )
                    })}
                  </div>
                </div>
              )}
            </div>
          </div>
          {entityTrack === 'STICHTING' && (
            <StichtingAnbiPanel
              legalForm={legalForm}
              onLegalFormChange={handleLegalFormChange}
              sectionFilter="governance"
              formState={stichtingFormState}
              onFormStateChange={setStichtingFormState}
              budgetForm={stichtingBudgetForm}
              onBudgetFormChange={setStichtingBudgetForm}
              exportState={stichtingExportState}
              onExportStateChange={setStichtingExportState}
            />
          )}
        </div>
      )}

      {/* TAB 2: Co-Founder Equity Split & 4-Year Vesting (or Stichting Bestuur & Beleidsplan) */}
      {activeTab === 'equity' && entityTrack === 'STICHTING' && (
        <div className="space-y-6">
          <div className="rounded-xl border border-teal-500/30 bg-teal-500/[0.04] p-4 text-xs text-teal-700 flex items-center gap-3">
            <Scale className="h-5 w-5 text-teal-700 shrink-0" />
            <span>
              {isNl
                ? 'Een Nederlandse stichting heeft geen aandelen of winstuitkering (uitkeringsverbod Art. 2:285 lid 3 BW). Gebruik dit werkblad voor het driekoppige bestuur en uw ANBI Beleidsplan.'
                : 'A Dutch stichting has no equity shares, vesting, or dividend distribution (Art. 2:285(3) BW). Configure your 3-role bestuur and export your ANBI Beleidsplan below.'}
            </span>
          </div>
          <StichtingAnbiPanel
            legalForm={legalForm}
            onLegalFormChange={handleLegalFormChange}
            sectionFilter="all"
            formState={stichtingFormState}
            onFormStateChange={setStichtingFormState}
            budgetForm={stichtingBudgetForm}
            onBudgetFormChange={setStichtingBudgetForm}
            exportState={stichtingExportState}
            onExportStateChange={setStichtingExportState}
          />
        </div>
      )}

      {activeTab === 'equity' && entityTrack !== 'STICHTING' && (
        <div className="space-y-6">
          <div className="rounded-xl border border-teal-500/30 bg-teal-500/[0.04] p-4 text-xs text-teal-700 flex items-center gap-3">
            <Scale className="h-5 w-5 text-teal-700 shrink-0" />
            <span>
              {isNl
                ? 'Eerlijke aandelenverdeling op basis van daadwerkelijke inbreng (Slicing Pie-principe). Inclusief 4-jaars reverse vesting met 1-jaars cliff om de continuïteit en investeerbaarheid te borgen.'
                : 'Fair contribution-weighted equity split based on commitment, IP, capital, and domain network. Includes 4-year reverse vesting with a 1-year cliff to protect venture stability.'}
            </span>
          </div>

          {/* Founders Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {founders.map((f, _idx) => {
              const resF = equityResult?.founders?.find(r => r.id === f.id)
              return (
                <div key={f.id} className="rounded-2xl border border-border bg-card p-5 shadow-sm space-y-4">
                  <div className="flex items-start justify-between">
                    <div>
                      <input
                        type="text"
                        value={f.name}
                        onChange={e => updateFounder(f.id, 'name', e.target.value)}
                        className="font-bold text-foreground text-sm bg-transparent border-b border-transparent hover:border-border focus:border-teal-500 outline-none"
                      />
                      <input
                        type="text"
                        value={f.role_title}
                        onChange={e => updateFounder(f.id, 'role_title', e.target.value)}
                        className="text-xs text-muted-foreground bg-transparent border-b border-transparent hover:border-border focus:border-teal-500 outline-none block mt-0.5"
                      />
                    </div>
                    {founders.length > 1 && (
                      <button
                        type="button"
                        onClick={() => removeFounder(f.id)}
                        className="text-muted-foreground hover:text-red-500 p-1"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    )}
                  </div>

                  {resF && (
                    <div className="rounded-xl bg-teal-500/10 border border-teal-500/20 p-3 text-center">
                      <span className="text-xs font-semibold text-teal-700 uppercase">{isNl ? 'Berekend Aandeel' : 'Calculated Equity'}</span>
                      <div className="text-3xl font-extrabold text-teal-700 mt-1">{resF.calculated_equity_percent}%</div>
                      <span className="text-[11px] text-muted-foreground block mt-1">
                        {resF.cliff_release_percent}% na 12m cliff · daarna {resF.monthly_vested_percent}%/mnd
                      </span>
                    </div>
                  )}

                  <div className="space-y-2 text-xs">
                    <div>
                      <label className="font-medium text-foreground block mb-0.5">
                        {isNl ? 'Uren per week' : 'Hours per week'}: {f.hours_per_week}h
                      </label>
                      <input
                        type="range"
                        min="10"
                        max="60"
                        step="5"
                        value={f.hours_per_week}
                        onChange={e => updateFounder(f.id, 'hours_per_week', Number(e.target.value))}
                        className="w-full accent-teal-600"
                      />
                    </div>

                    <div>
                      <label className="font-medium text-foreground block mb-0.5">
                        {isNl ? 'Eigen Kapitaalinleg (€)' : 'Cash Invested (€)'}: €{Number(f.cash_invested_eur).toLocaleString()}
                      </label>
                      <input
                        type="range"
                        min="0"
                        max="50000"
                        step="2500"
                        value={f.cash_invested_eur}
                        onChange={e => updateFounder(f.id, 'cash_invested_eur', Number(e.target.value))}
                        className="w-full accent-teal-600"
                      />
                    </div>

                    <div className="pt-2 space-y-1.5 border-t border-border">
                      <label className="flex items-center gap-2 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={f.originator_of_idea}
                          onChange={e => updateFounder(f.id, 'originator_of_idea', e.target.checked)}
                          className="rounded border-border accent-teal-600"
                        />
                        <span>{isNl ? 'Bedenker van het initiële idee' : 'Originator of initial idea'}</span>
                      </label>

                      <label className="flex items-center gap-2 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={f.technical_ip_creator}
                          onChange={e => updateFounder(f.id, 'technical_ip_creator', e.target.checked)}
                          className="rounded border-border accent-teal-600"
                        />
                        <span>{isNl ? 'Bouwer van technische IP / software' : 'Technical IP creator / prototype author'}</span>
                      </label>

                      <label className="flex items-center gap-2 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={f.has_relevant_network}
                          onChange={e => updateFounder(f.id, 'has_relevant_network', e.target.checked)}
                          className="rounded border-border accent-teal-600"
                        />
                        <span>{isNl ? 'Relevante commerciële netwerk / pilots' : 'Introduces commercial pilots / network'}</span>
                      </label>
                    </div>
                  </div>
                </div>
              )
            })}

            {/* Add Founder Card */}
            <div
              onClick={addFounder}
              className="rounded-2xl border-2 border-dashed border-border hover:border-teal-500/50 bg-card/40 p-6 flex flex-col items-center justify-center text-center cursor-pointer min-h-[320px] transition-colors"
            >
              <div className="rounded-full bg-teal-500/10 p-3 text-teal-700 mb-2">
                <Plus className="h-6 w-6" />
              </div>
              <span className="font-semibold text-sm text-foreground">{isNl ? 'Mede-oprichter Toevoegen' : 'Add Co-Founder'}</span>
              <p className="text-xs text-muted-foreground mt-1 max-w-xs">
                {isNl ? 'Voeg een teamlid toe om de equity verhoudingen opnieuw te wegen.' : 'Add another team member to dynamically adjust equity weightings.'}
              </p>
            </div>
          </div>

          {/* Vesting Timeline Sample */}
          {equityResult?.vesting_milestones_sample && (
            <div className="rounded-2xl border border-border bg-card p-6 shadow-sm space-y-4">
              <h2 className="text-base font-bold text-foreground">
                {isNl ? 'Standaard 48-Maanden Vesting Tijdlijn' : 'Standard 48-Month Reverse Vesting Schedule'}
              </h2>
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs">
                {equityResult.vesting_milestones_sample.map((m) => (
                  <div key={m.month} className="rounded-xl border border-border bg-muted/20 p-3 space-y-1">
                    <span className="font-mono font-bold text-teal-700">{m.month} {isNl ? 'mnd' : 'mo'}</span>
                    <div className="text-base font-extrabold text-foreground">{m.vested_percent_cumulative}%</div>
                    <p className="text-[10px] text-muted-foreground leading-tight">{m.milestone_label}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 3: Runway, Burn Rate & Unit Economics (or Stichting Subsidy & SROI Budget) */}
      {activeTab === 'runway' && entityTrack === 'STICHTING' && (
        <StichtingAnbiPanel
          legalForm={legalForm}
          onLegalFormChange={handleLegalFormChange}
          sectionFilter="budget"
          formState={stichtingFormState}
          onFormStateChange={setStichtingFormState}
          budgetForm={stichtingBudgetForm}
          onBudgetFormChange={setStichtingBudgetForm}
          exportState={stichtingExportState}
          onExportStateChange={setStichtingExportState}
        />
      )}

      {activeTab === 'runway' && entityTrack !== 'STICHTING' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Input Sliders */}
            <div className="rounded-2xl border border-border bg-card p-6 shadow-sm space-y-4">
              <h2 className="text-base font-bold text-foreground flex items-center gap-2">
                <DollarSign className="h-5 w-5 text-teal-700" />
                {isNl ? 'Financiële Input & Kosten' : 'Financial Variables & Runway'}
              </h2>

              <div className="space-y-3 pt-2 text-xs">
                <div>
                  <label className="font-semibold text-foreground block mb-0.5">
                    {isNl ? 'Huidige Kasreserve (€)' : 'Current Bank Cash Reserve (€)'}: €{Number(runwayForm.current_cash_reserve_eur).toLocaleString()}
                  </label>
                  <input
                    type="range"
                    min="5000"
                    max="200000"
                    step="5000"
                    value={runwayForm.current_cash_reserve_eur}
                    onChange={e => setRunwayForm({ ...runwayForm, current_cash_reserve_eur: Number(e.target.value) })}
                    className="w-full accent-teal-600"
                  />
                </div>

                <div>
                  <label className="font-semibold text-foreground block mb-0.5">
                    {isNl ? 'Vaste Maandkosten (€)' : 'Monthly Fixed Costs (€)'}: €{Number(runwayForm.monthly_fixed_costs_eur).toLocaleString()}
                  </label>
                  <input
                    type="range"
                    min="1000"
                    max="25000"
                    step="500"
                    value={runwayForm.monthly_fixed_costs_eur}
                    onChange={e => setRunwayForm({ ...runwayForm, monthly_fixed_costs_eur: Number(e.target.value) })}
                    className="w-full accent-teal-600"
                  />
                </div>

                <div>
                  <label className="font-semibold text-foreground block mb-0.5">
                    {isNl ? 'Huidige Maandomzet (MRR €)' : 'Monthly Recurring Revenue (MRR €)'}: €{Number(runwayForm.monthly_revenue_eur).toLocaleString()}
                  </label>
                  <input
                    type="range"
                    min="0"
                    max="30000"
                    step="500"
                    value={runwayForm.monthly_revenue_eur}
                    onChange={e => setRunwayForm({ ...runwayForm, monthly_revenue_eur: Number(e.target.value) })}
                    className="w-full accent-teal-600"
                  />
                </div>

                <div>
                  <label className="font-semibold text-foreground block mb-0.5">
                    {isNl ? 'Klantwervingskosten (CAC €)' : 'Customer Acquisition Cost (CAC €)'}: €{Number(runwayForm.cac_acquisition_cost_eur).toLocaleString()}
                  </label>
                  <input
                    type="range"
                    min="20"
                    max="800"
                    step="20"
                    value={runwayForm.cac_acquisition_cost_eur}
                    onChange={e => setRunwayForm({ ...runwayForm, cac_acquisition_cost_eur: Number(e.target.value) })}
                    className="w-full accent-teal-600"
                  />
                </div>

                <div>
                  <label className="font-semibold text-foreground block mb-0.5">
                    {isNl ? 'Omzet per klant/mnd (ARPU €)' : 'Monthly Revenue per Customer (ARPU €)'}: €{Number(runwayForm.arpu_monthly_revenue_per_customer_eur).toLocaleString()}
                  </label>
                  <input
                    type="range"
                    min="15"
                    max="300"
                    step="5"
                    value={runwayForm.arpu_monthly_revenue_per_customer_eur}
                    onChange={e => setRunwayForm({ ...runwayForm, arpu_monthly_revenue_per_customer_eur: Number(e.target.value) })}
                    className="w-full accent-teal-600"
                  />
                </div>
              </div>

              <button
                type="button"
                onClick={syncCanonicalRunway}
                disabled={syncingRunway}
                className="w-full rounded-xl bg-teal-700 px-4 py-2.5 text-xs font-semibold text-white hover:bg-teal-600 disabled:opacity-60 transition-colors"
              >
                {syncingRunway
                  ? (isNl ? 'Synchroniseren...' : 'Syncing...')
                  : (isNl ? 'Synchroniseer met Venture Runway' : 'Sync to Canonical Venture Runway')}
              </button>
            </div>

            {/* Results Dashboard */}
            <div className="lg:col-span-2 space-y-6">
              {runwayResult?.metrics && (
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                  <div className="rounded-2xl border border-teal-500/30 bg-teal-500/[0.04] p-4 text-center">
                    <span className="text-xs font-semibold text-muted-foreground uppercase">{isNl ? 'Runway Resterend' : 'Cash Runway'}</span>
                    <div className="text-2xl font-extrabold text-teal-700 mt-1">
                      {runwayResult.metrics.runway_months >= 900 ? 'Winstgevend' : `${runwayResult.metrics.runway_months} mnd`}
                    </div>
                    <span className="text-[10px] text-muted-foreground block mt-0.5 font-bold uppercase">{runwayResult.metrics.runway_status}</span>
                  </div>

                  <div className="rounded-2xl border border-border bg-card p-4 text-center">
                    <span className="text-xs font-semibold text-muted-foreground uppercase">{isNl ? 'Netto Maandburn' : 'Net Monthly Burn'}</span>
                    <div className="text-2xl font-extrabold text-foreground mt-1">€{runwayResult.metrics.net_monthly_burn_eur.toLocaleString()}</div>
                    <span className="text-[10px] text-muted-foreground block mt-0.5">Kosten minus omzet</span>
                  </div>

                  <div className="rounded-2xl border border-border bg-card p-4 text-center">
                    <span className="text-xs font-semibold text-muted-foreground uppercase">{isNl ? 'LTV:CAC Ratio' : 'LTV:CAC Ratio'}</span>
                    <div className="text-2xl font-extrabold text-emerald-700 mt-1">{runwayResult.metrics.ltv_cac_ratio}:1</div>
                    <span className="text-[10px] text-muted-foreground block mt-0.5 font-bold uppercase">{runwayResult.metrics.ltv_cac_status}</span>
                  </div>

                  <div className="rounded-2xl border border-border bg-card p-4 text-center">
                    <span className="text-xs font-semibold text-muted-foreground uppercase">{isNl ? 'CAC Terugverdientijd' : 'CAC Payback'}</span>
                    <div className="text-2xl font-extrabold text-foreground mt-1">{runwayResult.metrics.cac_payback_months} mnd</div>
                    <span className="text-[10px] text-muted-foreground block mt-0.5">Doel: &lt; 12 maanden</span>
                  </div>
                </div>
              )}

              {/* Recommendations */}
              {runwayResult?.recommendations && (
                <div className="rounded-2xl border border-border bg-card p-5 space-y-2">
                  <h2 className="text-xs font-bold text-foreground uppercase tracking-wider flex items-center gap-1.5">
                    <Sparkles className="h-4 w-4 text-teal-700" />
                    {isNl ? 'Financiële Aanbevelingen' : 'Operational Recommendations'}
                  </h2>
                  <ul className="space-y-1.5 text-xs text-muted-foreground">
                    {runwayResult.recommendations.map((rec, i) => (
                      <li key={i} className="flex items-start gap-2">
                        <CheckCircle2 className="h-3.5 w-3.5 text-teal-700 mt-0.5 shrink-0" />
                        <span>{rec}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Sensitivity Matrix */}
              {runwayResult?.sensitivity_analysis && (
                <div className="rounded-2xl border border-border bg-card overflow-hidden shadow-sm">
                  <div className="px-5 py-3 border-b border-border bg-muted/20">
                    <h2 className="font-semibold text-xs text-foreground uppercase tracking-wider">
                      {isNl ? 'Gevoeligheidsanalyse (3 Scenario’s)' : 'Sensitivity Matrix (3 Operational Scenarios)'}
                    </h2>
                  </div>
                  <table className="w-full text-left text-xs text-foreground">
                    <thead className="bg-muted/40 border-b border-border text-[11px] uppercase font-semibold text-muted-foreground">
                      <tr>
                        <th className="px-4 py-2.5">Scenario</th>
                        <th className="px-4 py-2.5">LTV:CAC Ratio</th>
                        <th className="px-4 py-2.5">Runway (mnd)</th>
                        <th className="px-4 py-2.5">CAC Terugverdientijd</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {runwayResult.sensitivity_analysis.map((s, idx) => (
                        <tr key={idx} className="hover:bg-muted/10">
                          <td className="px-4 py-2.5 font-medium">{s.scenario}</td>
                          <td className="px-4 py-2.5 font-bold text-teal-700">{s.ltv_cac_ratio}:1</td>
                          <td className="px-4 py-2.5 font-mono">{s.runway_months >= 900 ? 'Winstgevend' : `${s.runway_months} mnd`}</td>
                          <td className="px-4 py-2.5">{s.cac_payback_months} mnd</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {/* Growth Strategy Posture */}
              {runwayResult?.growth_strategy && (
                <div className="rounded-2xl border border-teal-500/20 bg-teal-500/[0.03] p-5 space-y-2 text-xs">
                  <div className="flex items-center justify-between">
                    <h2 className="font-bold text-foreground uppercase tracking-wider flex items-center gap-1.5">
                      <TrendingUp className="h-4 w-4 text-teal-700" />
                      {isNl ? 'Groeistrategie & Rule of 40' : 'Growth Strategy & Rule of 40'}
                    </h2>
                    {runwayResult.growth_strategy.recommended_posture && (
                      <span className="rounded-full bg-teal-500/15 px-2.5 py-0.5 font-bold text-teal-700">
                        {runwayResult.growth_strategy.recommended_posture}
                      </span>
                    )}
                  </div>
                  {runwayResult.growth_strategy.summary && (
                    <p className="text-muted-foreground leading-relaxed">{runwayResult.growth_strategy.summary}</p>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 4: VOS Operational Contacts & Tasks */}
      {activeTab === 'tasks' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Contacts Column */}
            <div className="rounded-2xl border border-border bg-card p-6 shadow-sm space-y-4">
              <h2 className="text-base font-bold text-foreground flex items-center gap-2">
                <Users className="h-5 w-5 text-teal-700" />
                {isNl ? 'Validerende Contacten (VOS)' : 'Validation Contacts (VOS)'}
              </h2>
              <p className="text-xs text-muted-foreground">
                {isNl ? 'Registreer vroege klanten, mentoren, pilotpartners en investeerders.' : 'Track early customers, mentors, pilot leads, and investors.'}
              </p>

              {/* Add Contact Form */}
              <form onSubmit={handleCreateContact} className="space-y-2 pt-2 border-t border-border">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  <input
                    type="text"
                    placeholder={isNl ? 'Naam contactpersoon...' : 'Contact name...'}
                    value={newContactName}
                    onChange={e => setNewContactName(e.target.value)}
                    className="rounded-lg border border-border bg-background p-2 text-xs text-foreground"
                    required
                  />
                  <select
                    value={newContactType}
                    onChange={e => setNewContactType(e.target.value)}
                    className="rounded-lg border border-border bg-background p-2 text-xs text-foreground"
                  >
                    <option value="CUSTOMER">Klant / Early Adopter</option>
                    <option value="MENTOR">Mentor / Adviseur</option>
                    <option value="INVESTOR">Investeerder / Angel</option>
                    <option value="PARTNER">Partner / Toeleverancier</option>
                  </select>
                </div>
                <div className="flex gap-2">
                  <input
                    type="email"
                    placeholder="E-mailadres..."
                    value={newContactEmail}
                    onChange={e => setNewContactEmail(e.target.value)}
                    className="flex-1 rounded-lg border border-border bg-background p-2 text-xs text-foreground"
                  />
                  <button
                    type="submit"
                    className="rounded-lg bg-teal-600 px-3 py-2 text-xs font-semibold text-white hover:bg-teal-700"
                  >
                    {isNl ? 'Opslaan' : 'Add'}
                  </button>
                </div>
              </form>

              {/* Contacts List */}
              <div className="divide-y divide-border pt-2 max-h-72 overflow-y-auto">
                {contacts.length === 0 ? (
                  <p className="text-xs text-muted-foreground py-4 text-center">{isNl ? 'Nog geen contacten geregistreerd.' : 'No contacts tracked yet.'}</p>
                ) : (
                  contacts.map(c => (
                    <div key={c.id} className="py-2.5 flex items-center justify-between text-xs">
                      <div>
                        <span className="font-semibold text-foreground">{c.name}</span>
                        {c.email && <span className="text-muted-foreground ml-2">({c.email})</span>}
                      </div>
                      <span className="rounded-full bg-muted px-2 py-0.5 text-[10px] font-bold text-muted-foreground">
                        {c.contact_type}
                      </span>
                    </div>
                  ))
                )}
              </div>
            </div>

            {/* Tasks Column */}
            <div className="rounded-2xl border border-border bg-card p-6 shadow-sm space-y-4">
              <h2 className="text-base font-bold text-foreground flex items-center gap-2">
                <CheckSquare className="h-5 w-5 text-teal-700" />
                {isNl ? 'Startup Lanceringstaken (VOS)' : 'Startup Launch Tasks (VOS)'}
              </h2>
              <p className="text-xs text-muted-foreground">
                {isNl ? 'Beheer concrete executietaken uit uw 30/60/90-dagen roadmap.' : 'Manage concrete execution tasks from your 30/60/90-day roadmap.'}
              </p>

              {/* Add Task Form */}
              <form onSubmit={handleCreateTask} className="flex gap-2 pt-2 border-t border-border">
                <input
                  type="text"
                  placeholder={isNl ? 'Nieuwe lanceertaak...' : 'New launch task...'}
                  value={newTaskTitle}
                  onChange={e => setNewTaskTitle(e.target.value)}
                  className="flex-1 rounded-lg border border-border bg-background p-2 text-xs text-foreground"
                  required
                />
                <select
                  value={newTaskPriority}
                  onChange={e => setNewTaskPriority(Number(e.target.value))}
                  className="rounded-lg border border-border bg-background p-2 text-xs text-foreground"
                >
                  <option value={1}>Prio 1 (Laag)</option>
                  <option value={3}>Prio 3 (Normaal)</option>
                  <option value={5}>Prio 5 (Kritiek)</option>
                </select>
                <button
                  type="submit"
                  className="rounded-lg bg-teal-600 px-3 py-2 text-xs font-semibold text-white hover:bg-teal-700"
                >
                  {isNl ? 'Toevoegen' : 'Add'}
                </button>
              </form>

              {/* Tasks List */}
              <div className="divide-y divide-border pt-2 max-h-72 overflow-y-auto">
                {tasks.length === 0 ? (
                  <p className="text-xs text-muted-foreground py-4 text-center">{isNl ? 'Geen actieve taken.' : 'No active tasks.'}</p>
                ) : (
                  tasks.map(t => {
                    const isDone = t.status === 'COMPLETED'
                    return (
                      <div key={t.id} className="py-2.5 flex items-center justify-between text-xs">
                        <div className="flex items-center gap-2.5 flex-1 mr-2">
                          <input
                            type="checkbox"
                            checked={isDone}
                            onChange={() => handleToggleTaskStatus(t)}
                            className="rounded border-border accent-teal-600 cursor-pointer"
                          />
                          <span className={`${isDone ? 'line-through text-muted-foreground' : 'text-foreground font-medium'}`}>
                            {t.title}
                          </span>
                        </div>
                        <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                          t.priority >= 4 ? 'bg-red-500/10 text-red-700' : 'bg-muted text-muted-foreground'
                        }`}>
                          Prio {t.priority}
                        </span>
                      </div>
                    )
                  })
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
