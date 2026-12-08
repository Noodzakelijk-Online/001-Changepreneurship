import React, { useState, useEffect, useMemo } from "react";
import { BUSINESS_PROTOTYPE_TESTING_QUESTIONS } from "./ComprehensiveQuestionBank.jsx";
import { Rocket, Target, Wrench, Wallet, Users, UserCheck, Loader2, AlertTriangle, Gauge } from "lucide-react";
import { useAssessment } from "../../contexts/AssessmentContext";
import { useNavigate } from "react-router";
import AssessmentShell from "./AssessmentShell";
import ProfileDetectionBadge from './AdaptiveProfileDisclosure.jsx'
import usePhaseDeliverable from "../../hooks/usePhaseDeliverable";


const SIGNAL_COLOR = {
  STRONG: 'text-emerald-700 border-emerald-500/30 bg-emerald-500/10',
  MODERATE: 'text-primary border-primary/30 bg-primary/10',
  WEAK: 'text-amber-800 border-amber-500/30 bg-amber-500/10',
  NONE: 'text-red-700 border-red-500/30 bg-red-500/10',
}

const SECTION_ICONS = {
  'traction': Rocket,
  'conversion': Target,
  'delivery': Wrench,
  'financial-reality': Wallet,
  'customer-response': Users,
  'founder-performance': UserCheck,
}

const ReportResultPanel = ({ status, deliverable, error, retry }) => {
  if (status === 'loading' || status === 'generating') {
    return (
      <div className="flex-1 flex flex-col items-center justify-center gap-4 py-16 text-muted-foreground">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
        <p className="text-sm">{status === 'generating' ? 'Generating your Business Prototype Test Report…' : 'Loading…'}</p>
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

  const signal = deliverable.scale_readiness || 'NONE'
  return (
    <div className="flex-1 space-y-6">
      <div className="text-center">
        <div className={`inline-flex items-center gap-2 px-4 py-1.5 rounded-full border text-sm font-semibold mb-3 ${SIGNAL_COLOR[signal] || SIGNAL_COLOR.NONE}`}>
          <Gauge className="h-4 w-4" />
          Scale Readiness: {signal} ({deliverable.scale_score ?? '—'}/100)
        </div>
        <h2 className="text-xl font-bold text-foreground mb-1">Business Prototype Test Report</h2>
        <p className="text-muted-foreground text-sm">{deliverable.recommended_mode}</p>
      </div>
      <div className="bg-card border border-border rounded-xl p-5 space-y-4">
        {Array.isArray(deliverable.what_worked) && deliverable.what_worked.length > 0 && (
          <div>
            <p className="text-xs uppercase tracking-wide text-muted-foreground mb-1.5">What worked</p>
            <ul className="space-y-1">
              {deliverable.what_worked.map((w, i) => (
                <li key={i} className="text-sm text-emerald-700">• {w}</li>
              ))}
            </ul>
          </div>
        )}
        {Array.isArray(deliverable.what_broke) && deliverable.what_broke.length > 0 && (
          <div>
            <p className="text-xs uppercase tracking-wide text-muted-foreground mb-1.5">What broke</p>
            <ul className="space-y-1">
              {deliverable.what_broke.map((w, i) => (
                <li key={i} className="text-sm text-amber-800 flex items-start gap-2">
                  <AlertTriangle className="h-3.5 w-3.5 mt-0.5 flex-shrink-0" />
                  {w}
                </li>
              ))}
            </ul>
          </div>
        )}
        {Array.isArray(deliverable.next_90_day_plan) && deliverable.next_90_day_plan.length > 0 && (
          <div>
            <p className="text-xs uppercase tracking-wide text-muted-foreground mb-1.5">Next 90 days</p>
            <ul className="space-y-1">
              {deliverable.next_90_day_plan.map((w, i) => (
                <li key={i} className="text-sm text-foreground">{i + 1}. {w}</li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  )
}

const BusinessPrototypeTesting = () => {
  const { assessmentData, updateResponse, completePhase,
    getUserProfileType, getProfileConfidence, isProfileDetected,
    getSkippedQuestions, processQuestionsWithAdaptiveLogic, saveStates, retryFailedSaves, journeyContext } = useAssessment();
  const navigate = useNavigate();
  const [currentSection, setCurrentSection] = useState('traction');
  const [sectionProgress, setSectionProgress] = useState({});
  const responses = useMemo(
    () => assessmentData.business_prototype_testing?.responses || {},
    [assessmentData.business_prototype_testing?.responses],
  );

  const profileType = getUserProfileType();
  const profileConfidence = getProfileConfidence();
  const profileDetected = isProfileDetected();

  const questionSections = useMemo(() => Object.values(BUSINESS_PROTOTYPE_TESTING_QUESTIONS), []);
  const sections = useMemo(() => ([
    ...questionSections.map(s => ({ ...s, icon: SECTION_ICONS[s.id] })),
    { id: 'results', title: 'Report', questions: [] },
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
    dataEndpoint: '/v1/phase7/prototype-test',
    submitEndpoint: '/v1/phase7/submit',
    resultEndpoint: '/v1/phase7/report',
    resultKey: 'report',
    isComplete,
    baseSaveState: saveStates.business_prototype_testing,
    retryBaseSave: () => retryFailedSaves('business_prototype_testing'),
  });

  const handleResponse = (sectionId, questionId, answer) => {
    updateResponse('business_prototype_testing', questionId, answer, sectionId);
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
      phaseName="Business Prototype Testing"
      phaseNumber={7}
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
          await completePhase('business_prototype_testing', () => navigate('/dashboard'))
        }
      }}
      canAdvance={canAdvance}
      nextLabel="Complete Assessment"
      skippedQuestions={skippedIds}
      processedSections={
        profileDetected
          ? sections.map(s => ({ ...s, questions: processQuestionsWithAdaptiveLogic(s.questions || [], 'business_prototype_testing') }))
          : null
      }
      headerExtra={profileDetected ? <ProfileDetectionBadge profileType={profileType} confidence={profileConfidence} /> : null}
    >
      {isComplete ? <ReportResultPanel status={status} deliverable={deliverable} error={error} retry={retry} /> : null}
    </AssessmentShell>
  );
};

export default BusinessPrototypeTesting;
