import React, { useState, useEffect, useMemo } from "react";
import { PRODUCT_CONCEPT_TESTING_QUESTIONS } from "./ComprehensiveQuestionBank.jsx";
import { Lightbulb, FlaskConical, MessageSquare, ClipboardCheck, Loader2, AlertTriangle, TrendingUp } from "lucide-react";
import { useAssessment } from "../../contexts/AssessmentContext";
import AssessmentShell from "./AssessmentShell";
import ProfileDetectionBadge from './AdaptiveProfileDisclosure.jsx'
import usePhaseDeliverable from "../../hooks/usePhaseDeliverable";


const SIGNAL_COLOR = {
  STRONG: 'text-emerald-700 border-emerald-500/30 bg-emerald-500/10',
  MODERATE: 'text-primary border-primary/30 bg-primary/10',
  WEAK: 'text-amber-800 border-amber-500/30 bg-amber-500/10',
  NONE: 'text-red-700 border-red-500/30 bg-red-500/10',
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
      <div className="flex-1 flex flex-col items-center justify-center gap-4 py-16 text-muted-foreground">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
        <p className="text-sm">{status === 'generating' ? 'Generating your Product Concept Test Result…' : 'Loading…'}</p>
      </div>
    )
  }
  if (status === 'error') {
    return (
      <div className="flex-1 flex flex-col items-center justify-center gap-4 py-16 text-center">
        <AlertTriangle className="h-8 w-8 text-amber-800" />
        <p className="text-sm text-muted-foreground max-w-sm">{error || 'Could not generate your result yet.'}</p>
        <button type="button" onClick={retry} className="text-xs text-primary hover:text-primary underline">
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
        <h2 className="text-xl font-bold text-foreground mb-1">Product Concept Test Result</h2>
        <p className="text-muted-foreground text-sm">{DECISION_LABEL[decision] || decision}</p>
      </div>
      <div className="bg-card border border-border rounded-xl p-5 space-y-3">
        <p className="text-sm text-foreground">{deliverable.decision_rationale}</p>
        {Array.isArray(deliverable.blockers) && deliverable.blockers.length > 0 && (
          <div>
            <p className="text-xs uppercase tracking-wide text-muted-foreground mb-1.5">Blockers identified</p>
            <ul className="space-y-1">
              {deliverable.blockers.map((b, i) => (
                <li key={i} className="text-sm text-amber-800 flex items-start gap-2">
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
              <p className="text-muted-foreground text-xs">Contacted</p>
              <p className="text-foreground font-semibold">{deliverable.response_summary.total_contacted ?? '—'}</p>
            </div>
            <div>
              <p className="text-muted-foreground text-xs">Conversions</p>
              <p className="text-foreground font-semibold">{deliverable.response_summary.conversions ?? '—'}</p>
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
    getSkippedQuestions, processQuestionsWithAdaptiveLogic, saveStates, retryFailedSaves, journeyContext } = useAssessment();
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

  const skippedIds = useMemo(
    () => getSkippedQuestions(sections.flatMap(s => s.questions || [])).map(q => q.id),
    [getSkippedQuestions, sections],
  );
  const skippedSet = useMemo(() => new Set(skippedIds), [skippedIds]);

  useEffect(() => {
    const next = {}
    questionSections.forEach(s => {
      const activeQs = (s.questions || []).filter(q => !skippedSet.has(q.id))
      const secResp = responses[s.id] || {}
      const answered = activeQs.filter(q => secResp[q.id] !== undefined && secResp[q.id] !== null && secResp[q.id] !== '').length
      next[s.id] = activeQs.length > 0 ? Math.round((answered / activeQs.length) * 100) : 100
    })
    setSectionProgress(next)
  }, [questionSections, responses, skippedSet]);

  const overallProgress = questionSections.length
    ? Math.round(questionSections.reduce((sum, s) => {
      const activeQs = (s.questions || []).filter(q => !skippedSet.has(q.id))
      const secResp = responses[s.id] || {}
      const answered = activeQs.filter(q => secResp[q.id] !== undefined && secResp[q.id] !== null && secResp[q.id] !== '').length
      const pct = activeQs.length > 0 ? Math.round((answered / activeQs.length) * 100) : 100
      return sum + pct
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
    const activeQs = (section?.questions || []).filter(q => !skippedSet.has(q.id))
    const updated = { ...(responses[sectionId] || {}), [questionId]: answer }
    const answered = activeQs.filter(q => updated[q.id] !== undefined && updated[q.id] !== null && updated[q.id] !== '').length
    const progress = activeQs.length > 0 ? Math.round((answered / activeQs.length) * 100) : 100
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
      allAssessmentData={assessmentData}
      journeyContext={journeyContext}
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
      skippedQuestions={skippedIds}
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
