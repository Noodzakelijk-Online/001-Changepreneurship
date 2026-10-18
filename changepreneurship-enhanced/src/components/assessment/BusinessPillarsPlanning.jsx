import React, { useState, useEffect, useMemo, useCallback } from 'react'
import AssessmentShell from './AssessmentShell'
import { Users, Star, Building2, Calculator, Settings, Rocket, FileText, Lock, AlertTriangle, Sparkles, Loader2, CheckCircle2 } from 'lucide-react'
import { useAssessment } from '../../contexts/AssessmentContext'
import { useVentureState } from '../../contexts/VentureStateContext' // Sprint E5
import { USER_PROFILE_TYPES } from '../../contexts/AdaptiveAssessmentEngine'
import EvidencePromptBanner from '../evidence/EvidencePromptBanner'
import usePhaseDeliverable from '../../hooks/usePhaseDeliverable'
import { isAssessmentQuestionComplete } from './assessmentResponseCompletion.js'

const PROFILE_DISPLAY = {
  [USER_PROFILE_TYPES.BEGINNER_ENTREPRENEUR]:    { label: 'First-Time Founder',      color: 'text-cyan-400',   bg: 'bg-cyan-500/10 border-cyan-500/30' },
  [USER_PROFILE_TYPES.EXPERIENCED_PROFESSIONAL]: { label: 'Experienced Professional', color: 'text-indigo-400', bg: 'bg-indigo-500/10 border-indigo-500/30' },
  [USER_PROFILE_TYPES.SERIAL_ENTREPRENEUR]:      { label: 'Serial Entrepreneur',      color: 'text-purple-400', bg: 'bg-purple-500/10 border-purple-500/30' },
  [USER_PROFILE_TYPES.INDUSTRY_SPECIALIST]:      { label: 'Industry Specialist',      color: 'text-amber-400',  bg: 'bg-amber-500/10 border-amber-500/30' },
  [USER_PROFILE_TYPES.CREATIVE_INNOVATOR]:       { label: 'Creative Innovator',       color: 'text-pink-400',   bg: 'bg-pink-500/10 border-pink-500/30' },
}

const ProfileDetectionBadge = ({ profileType, confidence }) => {
  if (!profileType) return null
  const cfg = PROFILE_DISPLAY[profileType] || { label: profileType, color: 'text-gray-400', bg: 'bg-gray-800 border-gray-700' }
  return (
    <div className={`flex items-center gap-2 px-3 py-1.5 rounded-lg border text-xs font-medium ${cfg.bg} ${cfg.color}`}>
      <Sparkles className="h-3 w-3 flex-shrink-0" />
      <span>Profile detected: <strong>{cfg.label}</strong></span>
      {confidence >= 0.7 && <span className="opacity-60">({Math.round(confidence * 100)}%)</span>}
    </div>
  )
}

const EvidenceGateBanner = ({ lockReason }) => (
  <div className="min-h-screen bg-[#0a0a0f] flex items-center justify-center p-6">
    <div className="max-w-lg w-full bg-[#0d0d14] border border-red-500/40 rounded-2xl p-8 text-center">
      <div className="flex items-center justify-center w-16 h-16 rounded-full bg-red-500/10 border border-red-500/30 mx-auto mb-6">
        <Lock className="w-8 h-8 text-red-400" />
      </div>
      <h2 className="text-2xl font-bold text-white mb-3">Phase 4 is Locked</h2>
      <p className="text-slate-400 mb-6 leading-relaxed">
        {lockReason || (
          <>You must complete <span className="text-indigo-400 font-semibold">Phase 3 — Market Research</span> and
          add direct customer evidence before building your Business Pillars.</>
        )}
      </p>
      <div className="flex items-start gap-3 bg-amber-500/10 border border-amber-500/30 rounded-xl p-4 text-left mb-6">
        <AlertTriangle className="w-5 h-5 text-amber-400 flex-shrink-0 mt-0.5" />
        <p className="text-amber-300 text-sm">
          Business Pillars built without market evidence have a <strong>3× higher failure rate</strong>.
          Complete your market validation first to ensure your pillars are grounded in reality.
        </p>
      </div>
      <a
        href="/evidence-ledger"
        className="inline-block px-6 py-3 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold rounded-xl transition-colors mr-3"
      >
        Add Evidence →
      </a>
      <a
        href="/assessment/market-research"
        className="inline-block px-6 py-3 bg-white/5 hover:bg-white/10 border border-white/10 text-white font-semibold rounded-xl transition-colors"
      >
        Go to Phase 3
      </a>
    </div>
  </div>
);

const flattenPhaseResponses = responses => Object.values(responses || {}).reduce(
  (flattened, sectionResponses) => (
    sectionResponses && typeof sectionResponses === 'object'
      ? { ...flattened, ...sectionResponses }
      : flattened
  ),
  {},
)

const BlueprintResultPanel = ({ status, deliverable, error, retry }) => {
  if (status === 'loading' || status === 'generating') {
    return (
      <div className="flex items-center justify-center gap-3 py-8 text-sm text-slate-400" role="status" aria-live="polite">
        <Loader2 className="h-5 w-5 animate-spin text-indigo-400" />
        {status === 'generating' ? 'Generating your Business Pillars Blueprint…' : 'Loading your blueprint…'}
      </div>
    )
  }
  if (status === 'error') {
    return (
      <div className="flex flex-col items-center gap-3 py-8 text-center" role="alert">
        <AlertTriangle className="h-6 w-6 text-amber-400" />
        <p className="max-w-md text-sm text-slate-400">{error || 'Could not generate your blueprint yet.'}</p>
        <button type="button" onClick={retry} className="text-xs text-indigo-400 underline hover:text-indigo-300">
          Try again
        </button>
      </div>
    )
  }
  if (!deliverable) return null

  const ready = deliverable.ready_for_concept_testing === true
  return (
    <div className="flex items-start gap-3 rounded-xl border border-white/10 bg-white/[0.03] p-4" role="status" aria-live="polite">
      {ready
        ? <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-400" />
        : <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-400" />}
      <div>
        <p className="text-sm font-semibold text-white">
          {ready ? 'Business Pillars Blueprint ready' : 'Blueprint needs stronger pillars'}
        </p>
        <p className="mt-1 text-xs leading-relaxed text-slate-400">
          {ready
            ? 'Your saved answers produced the canonical blueprint required for Product Concept Testing.'
            : 'Review the unanswered or conflicting pillars above. The next phase stays locked until the blueprint is coherent.'}
        </p>
      </div>
    </div>
  )
}

const BusinessPillarsPlanning = () => {
  const {
    assessmentData,
    updateResponse,
    updateProgress,
    completePhase,
    updatePhase,
    getUserProfileType,
    getProfileConfidence,
    isProfileDetected,
    getSkippedQuestions,
    processQuestionsWithAdaptiveLogic,
    saveStates,
    retryFailedSaves,
  } = useAssessment()

  const profileType = getUserProfileType()
  const profileConfidence = getProfileConfidence()
  const profileDetected = isProfileDetected()

  const [currentSection, setCurrentSection] = useState('customer-segmentation')
  const [sectionProgress, setSectionProgress] = useState({})

  // Sprint E5: Gate is now read directly from VentureStateContext.
  // No more multi-step API checks — the backend is the single authority.
  const { phaseGates } = useVentureState()
  const gate = phaseGates.business_pillars || {}
  const gateBlocked = gate.locked ?? false
  const gateChecked = true // always immediately known from context

  const responses = useMemo(
    () => assessmentData.business_pillars?.responses || {},
    [assessmentData.business_pillars?.responses],
  )

  // Assessment sections configuration
  const sections = useMemo(() => [
    {
      id: 'customer-segmentation',
      title: 'Customer Segmentation',
      description: 'Define and prioritize your target customer segments',
      icon: Users,
      duration: '45-60 minutes',
      questions: customerSegmentationQuestions
    },
    {
      id: 'value-proposition',
      title: 'Value Proposition',
      description: 'Craft compelling value propositions for each segment',
      icon: Star,
      duration: '30-45 minutes',
      questions: valuePropositionQuestions
    },
    {
      id: 'business-model',
      title: 'Business Model',
      description: 'Design your revenue streams and cost structure',
      icon: Building2,
      duration: '60-90 minutes',
      questions: businessModelQuestions
    },
    {
      id: 'financial-planning',
      title: 'Financial Planning',
      description: 'Project revenues, costs, and funding requirements',
      icon: Calculator,
      duration: '90-120 minutes',
      questions: financialPlanningQuestions
    },
    {
      id: 'operational-strategy',
      title: 'Operations Strategy',
      description: 'Plan your key activities, resources, and partnerships',
      icon: Settings,
      duration: '60-75 minutes',
      questions: operationalStrategyQuestions
    },
    {
      id: 'go-to-market',
      title: 'Go-to-Market Strategy',
      description: 'Plan your launch and customer acquisition strategy',
      icon: Rocket,
      duration: '45-60 minutes',
      questions: goToMarketQuestions
    },
    {
      id: 'business-plan',
      title: 'Business Plan Summary',
      description: 'Your comprehensive business plan overview',
      icon: FileText,
      duration: '15 minutes',
      questions: []
    }
  ], [])

  const flattenedResponses = useMemo(
    () => flattenPhaseResponses(responses),
    [responses],
  )
  const assessableSections = sections.filter(section => section.questions?.length)
  const overallProgress = assessableSections.length
    ? Math.round(assessableSections.reduce((total, section) => {
      const requiredQuestions = section.questions.filter(question => question.required !== false)
      if (!requiredQuestions.length) return total + 100
      const answered = requiredQuestions.filter(question => isAssessmentQuestionComplete(
        question,
        responses[section.id]?.[question.id],
      )).length
      return total + Math.round((answered / requiredQuestions.length) * 100)
    }, 0) / assessableSections.length)
    : 0
  const isComplete = overallProgress >= 100
  const buildPhase4SavePayload = useCallback(
    pendingResponses => ({
      responses: { ...flattenedResponses, ...pendingResponses },
    }),
    [flattenedResponses],
  )
  const {
    canAdvance,
    deliverable,
    status,
    error,
    syncResponse,
    retry,
    flush: flushDedicatedSave,
    saveState,
    retrySave,
  } = usePhaseDeliverable({
    dataEndpoint: '/v1/phase4/pillars',
    submitEndpoint: '/v1/phase4/submit',
    resultEndpoint: '/v1/phase4/blueprint',
    resultKey: 'blueprint',
    isComplete,
    baseSaveState: saveStates.business_pillars,
    retryBaseSave: () => retryFailedSaves('business_pillars'),
    buildSavePayload: buildPhase4SavePayload,
    canUseDeliverable: blueprint => blueprint?.ready_for_concept_testing === true,
  })

  // Update section progress when responses change
  useEffect(() => {
    const newProgress = {}
    sections.forEach(section => {
      if (section.questions) {
        const answeredQuestions = Object.keys(responses[section.id] || {}).length
        const totalQuestions = section.questions.length
        newProgress[section.id] = totalQuestions > 0 ? Math.round((answeredQuestions / totalQuestions) * 100) : 0
      }
    })
    setSectionProgress(newProgress)
    
    updateProgress('business_pillars', overallProgress)
  }, [overallProgress, responses, sections, updateProgress])

  const handleResponse = (sectionId, questionId, answer) => {
    updateResponse('business_pillars', questionId, answer, sectionId)
    syncResponse(questionId, answer)
    const section = sections.find(s => s.id === sectionId)
    const total = section?.questions?.length || 1
    const updated = { ...(responses[sectionId] || {}), [questionId]: answer }
    const progress = Math.round((Object.keys(updated).length / total) * 100)
    setSectionProgress(prev => ({ ...prev, [sectionId]: progress }))
  }

  return (
    <>
      {!gateChecked && (
        <div className="min-h-screen bg-[#0a0a0f] flex items-center justify-center">
          <div className="w-8 h-8 border-2 border-indigo-500 border-t-transparent rounded-full animate-spin" />
        </div>
      )}
      {gateChecked && gateBlocked && (
        <>
          <EvidenceGateBanner lockReason={gate.lock_reason} />
          {/* Area 2: inline evidence prompt so user can add evidence without leaving */}
          <div className="max-w-2xl mx-auto px-4 pb-8">
            <EvidencePromptBanner phaseNum={3} phaseLabel="Market Research" minDirect={1} />
          </div>
        </>
      )}
      {gateChecked && !gateBlocked && (
    <AssessmentShell
      phaseName="Business Pillars"
      phaseNumber={4}
      sections={sections}
      currentSection={currentSection}
      onSectionChange={setCurrentSection}
      responses={responses}
      onResponse={handleResponse}
      saveState={saveState}
      onRetrySave={retrySave}
      sectionProgress={sectionProgress}
      onNext={async () => {
        if (!canAdvance) return
        const result = await flushDedicatedSave()
        if (result.success) {
          await completePhase('business_pillars', () => updatePhase('product_concept_testing'))
        }
      }}
      canAdvance={canAdvance}
      nextLabel="Next Phase: Product Concept Testing"
      requireCompleteResponses
      skippedQuestions={getSkippedQuestions(
        sections.flatMap(s => s.questions || [])
      ).map(q => q.id)}
      processedSections={
        profileDetected
          ? sections.map(s => ({
              ...s,
              questions: processQuestionsWithAdaptiveLogic(s.questions || [], 'business_pillars'),
            }))
          : null
      }
      headerExtra={
        profileDetected
          ? <ProfileDetectionBadge profileType={profileType} confidence={profileConfidence} />
          : null
      }
    >
      {isComplete ? (
        <BlueprintResultPanel
          status={status}
          deliverable={deliverable}
          error={error}
          retry={retry}
        />
      ) : null}
    </AssessmentShell>
      )}
    </>
  )
}
// Question definitions
const customerSegmentationQuestions = [
  {
    id: 'target-segments',
    question: 'Define your primary customer segments',
    description: 'Identify and describe the different groups of customers you plan to serve',
    type: 'customer-segments',
    required: true,
    maxSegments: 3,
    helpText: 'Focus on 2-3 segments maximum. Quality over quantity - it\'s better to serve fewer segments well.'
  },
  {
    id: 'segment-priority',
    question: 'Which customer segment will you focus on first, and why?',
    type: 'textarea',
    required: true,
    placeholder: 'Describe the segment you will target first, why it is your top priority, and how accessible they are...',
    helpText: 'Your first segment should have the highest combination of need, willingness to pay, and accessibility.'
  }
]

const valuePropositionQuestions = [
  {
    id: 'value-proposition-canvas',
    question: 'Create your value proposition canvas',
    description: 'Map how your products and services create value for customers',
    type: 'textarea',
    required: true,
    placeholder: 'Products & Services: (what you offer)\n\nGain Creators: (how you create gains for customers)\n\nPain Relievers: (how you relieve customer pains)\n\nCustomer Jobs: (what customers are trying to get done)\n\nCustomer Gains: (outcomes and benefits they want)\n\nCustomer Pains: (frustrations, obstacles, risks they face)',
    helpText: 'Focus on the fit between what customers want and what you offer. Be specific and concrete.'
  },
  {
    id: 'unique-selling-proposition',
    question: 'What is your unique selling proposition (USP)?',
    type: 'textarea',
    required: true,
    placeholder: 'In one clear sentence, what makes you uniquely valuable to customers?',
    helpText: 'Your USP should be clear, specific, and differentiate you from competitors.'
  }
]

const businessModelQuestions = [
  {
    id: 'business-model-canvas',
    question: 'Complete your business model canvas',
    description: 'Design the key components of your business model',
    type: 'textarea',
    required: true,
    placeholder: 'Key Partners: (who you rely on)\n\nKey Activities: (what you do to deliver value)\n\nKey Resources: (assets you need)\n\nValue Propositions: (what you offer each segment)\n\nCustomer Relationships: (how you interact with customers)\n\nChannels: (how you reach customers)\n\nCost Structure: (your main costs)\n\nRevenue Streams: (how you make money)',
    helpText: 'Think about how all the pieces fit together to create and deliver value profitably.'
  },
  {
    id: 'revenue-model',
    question: 'What is your primary revenue model?',
    type: 'multiple-choice',
    required: true,
    options: [
      { value: 'subscription', label: 'Subscription', description: 'Recurring monthly/annual fees' },
      { value: 'transaction', label: 'Transaction-based', description: 'Fee per transaction or sale' },
      { value: 'product-sales', label: 'Product Sales', description: 'One-time product purchases' },
      { value: 'service-fees', label: 'Service Fees', description: 'Fees for professional services' },
      { value: 'advertising', label: 'Advertising', description: 'Revenue from ads or sponsorships' },
      { value: 'freemium', label: 'Freemium', description: 'Free basic, paid premium features' }
    ],
    helpText: 'Choose the model that best aligns with your value proposition and customer preferences.'
  }
]

const financialPlanningQuestions = [
  {
    id: 'financial-projections',
    question: 'Create your financial projections',
    description: 'Project your revenues, costs, and funding requirements',
    type: 'textarea',
    required: true,
    placeholder: 'Year 1 Revenue: €\nYear 1 Costs: €\nYear 1 Net: €\n\nYear 2 Revenue: €\nYear 2 Costs: €\nYear 2 Net: €\n\nYear 3 Revenue: €\nYear 3 Costs: €\nYear 3 Net: €\n\nKey assumptions and notes:',
    helpText: 'Be realistic but optimistic. Base projections on market research and comparable businesses.'
  },
  {
    id: 'venture-financial-model',
    question: 'Add structured venture financial assumptions',
    description: 'These optional figures calculate an indicative operating margin, break-even year, and cash runway.',
    type: 'financial-model',
    required: false,
  },
  {
    id: 'risk-register',
    question: 'Build a structured venture risk register',
    description: 'Add risks one at a time so the blueprint can show likelihood, impact, and mitigation clearly.',
    type: 'risk-register',
    required: false,
  },
  {
    id: 'funding-strategy',
    question: 'How do you plan to fund your business?',
    type: 'multiple-choice',
    required: true,
    options: [
      { value: 'bootstrap', label: 'Bootstrap', description: 'Self-funded from personal savings' },
      { value: 'friends-family', label: 'Friends & Family', description: 'Funding from personal network' },
      { value: 'angel-investors', label: 'Angel Investors', description: 'Individual investor funding' },
      { value: 'venture-capital', label: 'Venture Capital', description: 'Professional VC funding' },
      { value: 'bank-loan', label: 'Bank Loan', description: 'Traditional debt financing' },
      { value: 'crowdfunding', label: 'Crowdfunding', description: 'Platform-based funding' }
    ],
    helpText: 'Consider your funding needs, timeline, and willingness to give up equity.'
  }
]

const operationalStrategyQuestions = [
  {
    id: 'key-resources',
    question: 'What are your key resources and capabilities?',
    type: 'resource-planning',
    required: true,
    categories: [
      {
        id: 'human-resources',
        label: 'Human Resources',
        description: 'Key team members and skills needed',
        placeholder: 'Founders, employees, advisors, consultants...'
      },
      {
        id: 'physical-resources',
        label: 'Physical Resources',
        description: 'Equipment, facilities, and physical assets',
        placeholder: 'Office space, equipment, inventory, manufacturing...'
      },
      {
        id: 'intellectual-resources',
        label: 'Intellectual Resources',
        description: 'IP, data, and knowledge assets',
        placeholder: 'Patents, trademarks, proprietary data, algorithms...'
      },
      {
        id: 'financial-resources',
        label: 'Financial Resources',
        description: 'Capital and financial assets needed',
        placeholder: 'Startup capital, working capital, credit lines...'
      }
    ],
    helpText: 'Focus on the resources that are most critical to your value proposition and competitive advantage.'
  },
  {
    id: 'key-partnerships',
    question: 'What key partnerships will you need?',
    type: 'textarea',
    required: true,
    placeholder: 'Describe strategic partnerships, suppliers, distributors, or other key relationships...',
    helpText: 'Think about partnerships that can help you access resources, capabilities, or markets more effectively.'
  }
]

const goToMarketQuestions = [
  {
    id: 'customer-acquisition',
    question: 'How will you acquire your first customers?',
    type: 'textarea',
    required: true,
    placeholder: 'Describe your customer acquisition strategy and tactics...',
    helpText: 'Be specific about channels, tactics, and how you\'ll measure success.'
  },
  {
    id: 'marketing-channels',
    question: 'What marketing channels will you use?',
    type: 'multiple-choice',
    required: true,
    options: [
      { value: 'digital-marketing', label: 'Digital Marketing', description: 'SEO, SEM, social media, content' },
      { value: 'direct-sales', label: 'Direct Sales', description: 'Personal selling and relationship building' },
      { value: 'partnerships', label: 'Channel Partners', description: 'Resellers, distributors, affiliates' },
      { value: 'referrals', label: 'Referral Program', description: 'Word-of-mouth and customer referrals' },
      { value: 'events', label: 'Events & Trade Shows', description: 'Industry events and networking' },
      { value: 'pr-media', label: 'PR & Media', description: 'Public relations and media coverage' }
    ],
    helpText: 'Choose channels where your target customers are most active and receptive.'
  },
  {
    id: 'launch-timeline',
    question: 'What is your launch timeline?',
    type: 'multiple-choice',
    required: true,
    options: [
      { value: '3-months', label: '3 Months', description: 'Quick launch with MVP' },
      { value: '6-months', label: '6 Months', description: 'Moderate development timeline' },
      { value: '12-months', label: '12 Months', description: 'Comprehensive product development' },
      { value: '18-months', label: '18+ Months', description: 'Complex product or regulatory requirements' }
    ],
    helpText: 'Balance speed to market with product readiness and market preparation.'
  }
]

export default BusinessPillarsPlanning
