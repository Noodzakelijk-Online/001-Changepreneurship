import React, { useState, useEffect, useMemo } from "react";
import { PRODUCT_CONCEPT_TESTING_QUESTIONS } from "./ComprehensiveQuestionBank.jsx";
import { Lightbulb, FlaskConical, MessageSquare, ClipboardCheck, Sparkles, Loader2, AlertTriangle, TrendingUp } from "lucide-react";
import { useAssessment } from "../../contexts/AssessmentContext";
import AssessmentShell from "./AssessmentShell";
import { USER_PROFILE_TYPES } from "../../contexts/AdaptiveAssessmentEngine";
import usePhaseDeliverable from "../../hooks/usePhaseDeliverable";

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

const SIGNAL_COLOR = {
  STRONG: 'text-emerald-400 border-emerald-500/30 bg-emerald-500/10',
  MODERATE: 'text-cyan-400 border-cyan-500/30 bg-cyan-500/10',
  WEAK: 'text-amber-400 border-amber-500/30 bg-amber-500/10',
  NONE: 'text-red-400 border-red-500/30 bg-red-500/10',
}

const DECISION_LABEL = {
  PROCEED: 'Proceed to Business Development',
  REVISE: 'Revise the concept',
  RETEST: 'Retest with a fresh group',
  PIVOT: 'Consider a pivot',
  STOP: 'Stop and reassess',
}

const SECTION_ICONS = {
  'test-design': Lightbulb,
  'method': FlaskConical,
  'response': MessageSquare,
  'evidence': ClipboardCheck,
}

const ConceptResultPanel = ({ status, deliverable, error, retry }) => {
  if (status === 'loading' || status === 'generating') {
    return (
      <div className="flex-1 flex flex-col items-center justify-center gap-4 py-16 text-gray-400">
        <Loader2 className="h-8 w-8 animate-spin text-cyan-400" />
        <p className="text-sm">{status === 'generating' ? 'Generating your Product Concept Test Result…' : 'Loading…'}</p>
      </div>
    )
  }
  if (status === 'error') {
    return (
      <div className="flex-1 flex flex-col items-center justify-center gap-4 py-16 text-center">
        <AlertTriangle className="h-8 w-8 text-amber-400" />
        <p className="text-sm text-gray-400 max-w-sm">{error || 'Could not generate your result yet.'}</p>
        <button type="button" onClick={retry} className="text-xs text-cyan-400 hover:text-cyan-300 underline">
          Try again
        </button>
      </div>
    )
  }
  if (!deliverable) return null

  const signal = deliverable.adoption_signal || 'NONE'
  const decision = deliverable.decision
  return (
    <div className="flex-1 space-y-6">
      <div className="text-center">
        <div className={`inline-flex items-center gap-2 px-4 py-1.5 rounded-full border text-sm font-semibold mb-3 ${SIGNAL_COLOR[signal] || SIGNAL_COLOR.NONE}`}>
          <TrendingUp className="h-4 w-4" />
          Adoption Signal: {signal}
        </div>
        <h2 className="text-xl font-bold text-white mb-1">Product Concept Test Result</h2>
        <p className="text-gray-500 text-sm">{DECISION_LABEL[decision] || decision}</p>
      </div>
      <div className="bg-gray-900/60 border border-gray-800 rounded-xl p-5 space-y-3">
        <p className="text-sm text-gray-300">{deliverable.decision_rationale}</p>
        {Array.isArray(deliverable.blockers) && deliverable.blockers.length > 0 && (
          <div>
            <p className="text-xs uppercase tracking-wide text-gray-500 mb-1.5">Blockers identified</p>
            <ul className="space-y-1">
              {deliverable.blockers.map((b, i) => (
                <li key={i} className="text-sm text-amber-300/90 flex items-start gap-2">
                  <AlertTriangle className="h-3.5 w-3.5 mt-0.5 flex-shrink-0" />
                  {b}
                </li>
              ))}
            </ul>
          </div>
        )}
        {deliverable.response_summary && (
          <div className="grid grid-cols-2 gap-3 pt-2 text-sm">
            <div>
              <p className="text-gray-500 text-xs">Contacted</p>
              <p className="text-white font-semibold">{deliverable.response_summary.total_contacted ?? '—'}</p>
            </div>
            <div>
              <p className="text-gray-500 text-xs">Conversions</p>
              <p className="text-white font-semibold">{deliverable.response_summary.conversions ?? '—'}</p>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

const ProductConceptTesting = () => {
  const { assessmentData, updateResponse, completePhase, updatePhase,
    getUserProfileType, getProfileConfidence, isProfileDetected,
    getSkippedQuestions, processQuestionsWithAdaptiveLogic, saveStates, retryFailedSaves } = useAssessment();
  const [currentSection, setCurrentSection] = useState('test-design');
  const [sectionProgress, setSectionProgress] = useState({});
  const responses = useMemo(
    () => assessmentData.product_concept_testing?.responses || {},
    [assessmentData.product_concept_testing?.responses],
  );

  const profileType = getUserProfileType();
  const profileConfidence = getProfileConfidence();
  const profileDetected = isProfileDetected();

  const questionSections = useMemo(() => Object.values(PRODUCT_CONCEPT_TESTING_QUESTIONS), []);
  const sections = useMemo(() => ([
    ...questionSections.map(s => ({ ...s, icon: SECTION_ICONS[s.id] })),
    { id: 'results', title: 'Result', questions: [] },
  ]), [questionSections]);

  useEffect(() => {
    const next = {}
    questionSections.forEach(s => {
      const answered = Object.keys(responses[s.id] || {}).length
      next[s.id] = Math.round((answered / s.questions.length) * 100)
    })
    setSectionProgress(next)
  }, [questionSections, responses]);

  const overallProgress = questionSections.length
    ? Math.round(questionSections.reduce((sum, s) => {
      const answered = Object.keys(responses[s.id] || {}).length
      return sum + Math.round((answered / s.questions.length) * 100)
    }, 0) / questionSections.length)
    : 0;
  const isComplete = overallProgress >= 100;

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
    dataEndpoint: '/v1/phase5/concept-tests',
    submitEndpoint: '/v1/phase5/submit',
    resultEndpoint: '/v1/phase5/result',
    resultKey: 'result',
    isComplete,
    baseSaveState: saveStates.product_concept_testing,
    retryBaseSave: () => retryFailedSaves('product_concept_testing'),
  });

  const handleResponse = (sectionId, questionId, answer) => {
    updateResponse('product_concept_testing', questionId, answer, sectionId);
    syncResponse(questionId, answer);
    const section = questionSections.find(s => s.id === sectionId)
    const total = section?.questions?.length || 1
    const updated = { ...(responses[sectionId] || {}), [questionId]: answer }
    const progress = Math.round((Object.keys(updated).length / total) * 100)
    setSectionProgress(prev => ({ ...prev, [sectionId]: progress }))
  };

  return (
    <AssessmentShell
      phaseName="Product Concept Testing"
      phaseNumber={5}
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
          await completePhase('product_concept_testing', () => updatePhase('business_development'))
        }
      }}
      canAdvance={canAdvance}
      nextLabel="Next Phase: Business Development"
      skippedQuestions={getSkippedQuestions(sections.flatMap(s => s.questions || [])).map(q => q.id)}
      processedSections={
        profileDetected
          ? sections.map(s => ({ ...s, questions: processQuestionsWithAdaptiveLogic(s.questions || [], 'product_concept_testing') }))
          : null
      }
      headerExtra={profileDetected ? <ProfileDetectionBadge profileType={profileType} confidence={profileConfidence} /> : null}
    >
      {isComplete ? <ConceptResultPanel status={status} deliverable={deliverable} error={error} retry={retry} /> : null}
    </AssessmentShell>
  );
};

export default ProductConceptTesting;
