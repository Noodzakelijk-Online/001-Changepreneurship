import React, { useState, useEffect, useMemo } from "react";
import { BUSINESS_DEVELOPMENT_QUESTIONS } from "./ComprehensiveQuestionBank.jsx";
import { TrendingUp, DollarSign, Rocket, Settings, ShieldAlert, Loader2, AlertTriangle, Gauge } from "lucide-react";
import { useAssessment } from "../../contexts/AssessmentContext";
import AssessmentShell from "./AssessmentShell";
import ProfileDetectionBadge from './AdaptiveProfileDisclosure.jsx'
import usePhaseDeliverable from "../../hooks/usePhaseDeliverable";


const LEVEL_COLOR = {
  HIGH: 'text-emerald-700 border-emerald-500/30 bg-emerald-500/10',
  MODERATE: 'text-primary border-primary/30 bg-primary/10',
  LOW: 'text-amber-800 border-amber-500/30 bg-amber-500/10',
  CRITICAL: 'text-red-700 border-red-500/30 bg-red-500/10',
}

const DECISION_LABEL = {
  PROCEED_TO_PROTOTYPE: 'Proceed to Prototype Testing',
  REVISE_COMPONENTS: 'Revise the flagged components',
  SEEK_PROFESSIONAL_SUPPORT: 'Seek professional support first',
  PAUSE_AND_VALIDATE: 'Pause and validate core assumptions',
}

const SECTION_ICONS = {
  'venture-summary': TrendingUp,
  'financial-model': DollarSign,
  'go-to-market': Rocket,
  'operations': Settings,
  'risk-roadmap': ShieldAlert,
}

const EnvironmentResultPanel = ({ status, deliverable, error, retry }) => {
  if (status === 'loading' || status === 'generating') {
    return (
      <div className="flex-1 flex flex-col items-center justify-center gap-4 py-16 text-muted-foreground">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
        <p className="text-sm">{status === 'generating' ? 'Generating your Personalized Venture Environment…' : 'Loading…'}</p>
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

  const level = deliverable.readiness_level || 'LOW'
  const decision = deliverable.decision
  const components = deliverable.component_status || {}

  return (
    <div className="flex-1 space-y-6">
      <div className="text-center">
        <div className={`inline-flex items-center gap-2 px-4 py-1.5 rounded-full border text-sm font-semibold mb-3 ${LEVEL_COLOR[level] || LEVEL_COLOR.LOW}`}>
          <Gauge className="h-4 w-4" />
          Readiness: {deliverable.readiness_score ?? '—'}/100 — {level}
        </div>
        <h2 className="text-xl font-bold text-foreground mb-1">Personalized Venture Environment</h2>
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
        {Object.keys(components).length > 0 && (
          <div className="grid grid-cols-2 gap-2 pt-2">
            {Object.entries(components).map(([key, c]) => (
              <div key={key} className="flex items-center justify-between text-xs bg-background rounded-lg px-3 py-2">
                <span className="text-muted-foreground capitalize">{key.replace(/_/g, ' ')}</span>
                <span className={c.status === 'COMPLETE' ? 'text-emerald-700' : c.status === 'PARTIAL' ? 'text-amber-800' : 'text-red-700'}>
                  {c.status}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

const BusinessDevelopmentDecisionMaking = () => {
  const { assessmentData, updateResponse, completePhase, updatePhase,
    getUserProfileType, getProfileConfidence, isProfileDetected,
    getSkippedQuestions, processQuestionsWithAdaptiveLogic, saveStates, retryFailedSaves, journeyContext } = useAssessment();
  const [currentSection, setCurrentSection] = useState('venture-summary');
  const [sectionProgress, setSectionProgress] = useState({});
  const responses = useMemo(
    () => assessmentData.business_development?.responses || {},
    [assessmentData.business_development?.responses],
  );

  const profileType = getUserProfileType();
  const profileConfidence = getProfileConfidence();
  const profileDetected = isProfileDetected();

  const questionSections = useMemo(() => Object.values(BUSINESS_DEVELOPMENT_QUESTIONS), []);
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
    dataEndpoint: '/v1/phase6/business-dev',
    submitEndpoint: '/v1/phase6/submit',
    resultEndpoint: '/v1/phase6/environment',
    resultKey: 'environment',
    isComplete,
    baseSaveState: saveStates.business_development,
    retryBaseSave: () => retryFailedSaves('business_development'),
  });

  const handleResponse = (sectionId, questionId, answer) => {
    updateResponse('business_development', questionId, answer, sectionId);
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
      phaseName="Business Development"
      phaseNumber={6}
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
          await completePhase('business_development', () => updatePhase('business_prototype_testing'))
        }
      }}
      canAdvance={canAdvance}
      nextLabel="Next Phase: Business Prototype Testing"
      skippedQuestions={skippedIds}
      processedSections={
        profileDetected
          ? sections.map(s => ({ ...s, questions: processQuestionsWithAdaptiveLogic(s.questions || [], 'business_development') }))
          : null
      }
      headerExtra={profileDetected ? <ProfileDetectionBadge profileType={profileType} confidence={profileConfidence} /> : null}
    >
      {isComplete ? <EnvironmentResultPanel status={status} deliverable={deliverable} error={error} retry={retry} /> : null}
    </AssessmentShell>
  );
};

export default BusinessDevelopmentDecisionMaking;
