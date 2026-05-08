import React, { useState, useEffect } from "react";
import { BUSINESS_DEVELOPMENT_QUESTIONS } from "./ComprehensiveQuestionBank.jsx";
import { TrendingUp, Sparkles } from "lucide-react";
import { useAssessment } from "../../contexts/AssessmentContext";
import AssessmentShell from "./AssessmentShell";
import { USER_PROFILE_TYPES } from "../../contexts/AdaptiveAssessmentEngine";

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

const BusinessDevelopmentDecisionMaking = () => {
  const { assessmentData, updateResponse, completePhase, updatePhase,
    getUserProfileType, getProfileConfidence, isProfileDetected,
    getSkippedQuestions, processQuestionsWithAdaptiveLogic } = useAssessment();
  const [sectionProgress, setSectionProgress] = useState({});
  const phaseData = assessmentData['business_development'] || {};
  const responses = phaseData.responses || {};

  const profileType = getUserProfileType();
  const profileConfidence = getProfileConfidence();
  const profileDetected = isProfileDetected();

  useEffect(() => {
    const answered = Object.keys(responses.general || {}).length;
    setSectionProgress({ general: Math.round((answered / BUSINESS_DEVELOPMENT_QUESTIONS.length) * 100) });
  }, [phaseData]);

  const sections = [{
    id: 'general',
    title: 'Business Development',
    icon: TrendingUp,
    questions: BUSINESS_DEVELOPMENT_QUESTIONS,
  }];

  const handleResponse = (sectionId, questionId, answer) => {
    updateResponse('business_development', questionId, answer, sectionId);
    const answered = Object.keys({ ...(responses[sectionId] || {}), [questionId]: answer }).length;
    const total = BUSINESS_DEVELOPMENT_QUESTIONS.length;
    setSectionProgress({ general: Math.round((answered / total) * 100) });
  };

  return (
    <AssessmentShell
      phaseName="Business Development"
      phaseNumber={6}
      sections={sections}
      currentSection="general"
      onSectionChange={() => {}}
      responses={responses}
      onResponse={handleResponse}
      sectionProgress={sectionProgress}
      onNext={() => completePhase('business_development', () => updatePhase('business_prototype_testing'))}
      nextLabel="Next Phase: Business Prototype Testing"
      skippedQuestions={getSkippedQuestions(sections.flatMap(s => s.questions || [])).map(q => q.id)}
      processedSections={
        profileDetected
          ? sections.map(s => ({ ...s, questions: processQuestionsWithAdaptiveLogic(s.questions || [], 'business_development') }))
          : null
      }
      headerExtra={profileDetected ? <ProfileDetectionBadge profileType={profileType} confidence={profileConfidence} /> : null}
    />
  );
};

export default BusinessDevelopmentDecisionMaking;
