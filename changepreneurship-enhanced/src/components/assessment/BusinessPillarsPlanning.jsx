import React, { useState, useEffect } from 'react'
import AssessmentShell from './AssessmentShell'
import { Users, Star, Building2, Calculator, Settings, Rocket, FileText, Lock, AlertTriangle, Sparkles } from 'lucide-react'
import { useAssessment } from '../../contexts/AssessmentContext'
import { useVentureState } from '../../contexts/VentureStateContext' // Sprint E5
import apiService from '../../services/api'
import { USER_PROFILE_TYPES } from '../../contexts/AdaptiveAssessmentEngine'
import EvidencePromptBanner from '../evidence/EvidencePromptBanner'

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

const EvidenceGateBanner = ({ lockReason, onDismiss }) => (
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

  const businessPillarsData = assessmentData['business_pillars'] || {}
  const responses = businessPillarsData.responses || {}

  // Assessment sections configuration
  const sections = [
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
  ]

  // Calculate overall progress
  const calculateOverallProgress = () => {
    const totalSections = sections.length - 1 // Exclude results section
    const completedSections = Object.values(sectionProgress).filter(progress => progress >= 100).length
    return Math.round((completedSections / totalSections) * 100)
  }

  // Calculate section progress
  const calculateSectionProgress = (sectionId) => {
    const section = sections.find(s => s.id === sectionId)
    if (!section || !section.questions) return 0
    
    const sectionResponses = responses[sectionId] || {}
    const answeredQuestions = Object.keys(sectionResponses).length
    const totalQuestions = section.questions.length
    
    return totalQuestions > 0 ? Math.round((answeredQuestions / totalQuestions) * 100) : 0
  }

  // Update section progress when responses change
  useEffect(() => {
    const newProgress = {}
    sections.forEach(section => {
      if (section.questions) {
        newProgress[section.id] = calculateSectionProgress(section.id)
      }
    })
    setSectionProgress(newProgress)
    
    // Update overall progress
    const overallProgress = calculateOverallProgress()
    updateProgress('business_pillars', overallProgress)
    
    // Complete phase if all sections are done
    if (overallProgress >= 100 && !businessPillarsData.completed) {
      completePhase('business_pillars')
    }
  }, [responses])

  const handleResponse = (sectionId, questionId, answer) => {
    updateResponse('business_pillars', questionId, answer, sectionId)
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
      sectionProgress={sectionProgress}
      onNext={() => completePhase('business_pillars', () => updatePhase('product_concept_testing'))}
      nextLabel="Next Phase: Product Concept Testing"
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
    />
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
