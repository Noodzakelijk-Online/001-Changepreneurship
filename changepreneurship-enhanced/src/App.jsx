import React, { useCallback, useEffect, useState, useRef } from "react";
import {
  BrowserRouter as Router,
  Routes,
  Route,
  Navigate,
  Outlet,
  useLocation,
  useParams,
} from "react-router";
import { slugToPhaseId } from './lib/assessmentPhases.js';
import { isPhaseAccessible, PHASE_NUMBER_TO_ID } from './lib/phaseAccess.js';
import { loadOnboardingStatus, ONBOARDING_STATUS } from './lib/onboardingState.js';
import {
  createDeletionSessionBinding,
  readDeletionOperationId,
  readDeletionReceipt,
} from './lib/accountDeletionState.js';
import {
  hasPendingWorkspaceInvitation,
  WORKSPACE_INVITATION_STORAGE_KEY,
} from './lib/workspaceInvitationState.js';
import PhaseGate from './components/assessment/PhaseGate.jsx';

import {
  User,
  Lightbulb,
  Search,
  Building,
  ArrowRight,
  ArrowLeft,
  CheckCircle,
  AlertTriangle,
  Loader2,
  RefreshCw,
  TestTube,
  Settings,
  Rocket,
} from "lucide-react";
import "./App.css";

// Navigation utilities
import { NavigationProvider } from "./contexts/NavigationContext.jsx";

// Contexts
import { AuthProvider } from "./contexts/AuthContext";
import { I18nProvider, useI18n } from './contexts/I18nContext.jsx';
import { VentureStateProvider } from "./contexts/VentureStateContext.jsx"; // Sprint E5
import {
  AssessmentProvider,
  useAssessment,
} from "./contexts/AssessmentContext";
import { useVentureState } from "./contexts/VentureStateContext"; // Sprint E5 (phase card locks)

// Components
const Phase1Form = React.lazy(() => import('./components/assessment/Phase1Form'));
const IdeaDiscoveryAssessment = React.lazy(() => import('./components/assessment/IdeaDiscoveryAssessment'));
const MarketResearchTools = React.lazy(() => import('./components/assessment/MarketResearchTools'));
const BusinessPillarsPlanning = React.lazy(() => import('./components/assessment/BusinessPillarsPlanning'));
const ProductConceptTesting = React.lazy(() => import('./components/assessment/ProductConceptTesting'));
const BusinessDevelopmentDecisionMaking = React.lazy(() => import('./components/assessment/BusinessDevelopmentDecisionMaking'));
const BusinessPrototypeTesting = React.lazy(() => import('./components/assessment/BusinessPrototypeTesting'));
const MVPActionReviewPage = React.lazy(() => import('./pages/MVPActionReviewPage.jsx'));
const LandingPage = React.lazy(() => import('./components/LandingPage'));
const ProjectResourcesPage = React.lazy(() => import('./pages/ProjectResourcesPage.jsx'));
const UnifiedDashboard = React.lazy(() => import('./components/dashboard/UnifiedDashboard'));
const ProfileSettings = React.lazy(() => import('./components/ProfileSettings'));
const AssessmentHistory = React.lazy(() => import('./components/AssessmentHistory'));
const AIInsightsPage = React.lazy(() => import('./pages/AIInsightsPage.jsx'));
const LoginPage = React.lazy(() => import('./pages/LoginPage.jsx'));
import PhaseCompletionPanel from "./components/assessment/PhaseCompletionPanel.jsx";
import SideNav from "./components/layout/SideNav.jsx";
import GlobalPlatformAlerts from "./components/layout/GlobalPlatformAlerts.jsx";
import NonProductionBanner from "./components/layout/NonProductionBanner.jsx";
const VentureProfilePage = React.lazy(() => import('./pages/VentureProfilePage.jsx'));
const ActionCenterPage = React.lazy(() => import('./pages/ActionCenterPage.jsx'));
const StrategyEnginePage = React.lazy(() => import('./pages/StrategyEnginePage.jsx'));
const VentureBuilderPage = React.lazy(() => import('./pages/VentureBuilderPage.jsx'));
const EvidenceLedgerPage = React.lazy(() => import('./pages/EvidenceLedgerPage.jsx'));
const GraduationPage = React.lazy(() => import('./pages/GraduationPage.jsx'));
const OperatingModePage = React.lazy(() => import('./pages/OperatingModePage.jsx'));
const PostJourneyCockpitPage = React.lazy(() => import('./pages/PostJourneyCockpitPage.jsx'));
const AccountSettingsPage = React.lazy(() => import('./pages/AccountSettingsPage.jsx'));
const ConnectedAccountsPage = React.lazy(() => import('./pages/ConnectedAccountsPage.jsx'));
const ConsentSettingsPage = React.lazy(() => import('./pages/ConsentSettingsPage.jsx'));
const OutcomeFollowUpPage = React.lazy(() => import('./pages/OutcomeFollowUpPage.jsx'));
const FinancialRecordsPage = React.lazy(() => import('./pages/FinancialRecordsPage.jsx'));
const ValueZonePage = React.lazy(() => import('./pages/ValueZonePage.jsx'));
const MindMappingPage = React.lazy(() => import('./pages/MindMappingPage.jsx'));
const OnboardingPage = React.lazy(() => import('./pages/OnboardingPage.jsx'));
const StabilizationTrackPage = React.lazy(() => import('./pages/StabilizationTrackPage.jsx'));
const ReentryPage = React.lazy(() => import('./pages/ReentryPage.jsx'));
const AssumptionTrackerPage = React.lazy(() => import('./pages/AssumptionTrackerPage.jsx'));
const VentureEnvironmentPage = React.lazy(() => import('./pages/VentureEnvironmentPage.jsx'));
const ClosurePivotPage = React.lazy(() => import('./pages/ClosurePivotPage.jsx'));
const ProfessionalReferralPage = React.lazy(() => import('./pages/ProfessionalReferralPage.jsx'));
const PricingPage = React.lazy(() => import('./pages/PricingPage.jsx'));
const BillingPage = React.lazy(() => import('./pages/BillingPage.jsx'));
const PrivacyPage = React.lazy(() => import('./pages/PrivacyPage.jsx'));
const AccountDeletionConfirmationPage = React.lazy(() => import('./pages/AccountDeletionConfirmationPage.jsx'));
const NotificationInboxPage = React.lazy(() => import('./pages/NotificationInboxPage.jsx'));
const HelpCenterPage = React.lazy(() => import('./pages/HelpCenterPage.jsx'));
const WorkspaceTeamPage = React.lazy(() => import('./pages/WorkspaceTeamPage.jsx'));
const WorkspaceInvitationPage = React.lazy(() => import('./pages/WorkspaceInvitationPage.jsx'));
import { useAuth } from "./contexts/AuthContext";

// slugToPhaseId now imported from central mapping

const AssessmentPage = () => {
  const {
    assessmentHydration,
    currentPhase,
    retryAssessmentHydration,
    updatePhase,
  } = useAssessment();
  const { t } = useI18n();
  const { phaseGates, phaseSummary } = useVentureState(); // Sprint E5 / VSA: single source of truth
  const [selectedPhase, setSelectedPhase] = useState(null);
  const [blockedPhaseId, setBlockedPhaseId] = useState(null);
  const [pendingRequestedPhaseId, setPendingRequestedPhaseId] = useState(null);
  const params = useParams();
  const slugPhaseId = slugToPhaseId(params?.slug);
  const unknownSlug = params?.slug && !slugPhaseId;

  // gatesLoaded = VentureState has returned at least one gate
  const gatesLoaded = Object.keys(phaseGates || {}).length > 0;

  // Stable helper: open a phase (no guard — caller must check access first)
  const openPhase = (phaseId) => {
    setSelectedPhase(phaseId);
    updatePhase(phaseId);
    localStorage.setItem('cp_selected_phase', phaseId);
    setBlockedPhaseId(null);
  };

  // --- Phase 1: Parse URL/slug into a pending requested phase (no side effects yet) ---
  const initRef = useRef(false);
  useEffect(() => {
    if (initRef.current) return;
    initRef.current = true;
    if (slugPhaseId) {
      setPendingRequestedPhaseId(slugPhaseId);
      return;
    }
    const urlParams = new URLSearchParams(window.location.search);
    const phaseParam = urlParams.get('phase');
    if (phaseParam) {
      const phaseId = PHASE_NUMBER_TO_ID[parseInt(phaseParam)];
      if (phaseId) { setPendingRequestedPhaseId(phaseId); return; }
    }
    // At plain /assessment we always show the picker.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // --- Phase 2: Resolve pending request once gates are loaded ---
  useEffect(() => {
    if (!pendingRequestedPhaseId) return;
    if (!gatesLoaded) return; // wait for VentureState
    if (isPhaseAccessible(phaseGates, pendingRequestedPhaseId, gatesLoaded)) {
      openPhase(pendingRequestedPhaseId);
    } else {
      setBlockedPhaseId(pendingRequestedPhaseId);
      // Do not write to localStorage or selectedPhase
    }
    setPendingRequestedPhaseId(null);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pendingRequestedPhaseId, gatesLoaded, phaseGates]);

  const phases = [
    {
      id: "self_discovery",
      title: t('assessment.phase.selfDiscovery.title'),
      description: t('assessment.phase.selfDiscovery.description'),
      icon: User,
      color: "from-orange-500 to-red-500",
      duration: t('assessment.duration.60to90Minutes'),
      category: t('assessment.category.foundation'),
      component: Phase1Form,
    },
    {
      id: "idea_discovery",
      title: t('assessment.phase.ideaDiscovery.title'),
      description: t('assessment.phase.ideaDiscovery.description'),
      icon: Lightbulb,
      color: "from-blue-500 to-purple-500",
      duration: t('assessment.duration.90to120Minutes'),
      category: t('assessment.category.foundation'),
      component: IdeaDiscoveryAssessment,
    },
    {
      id: "market_research",
      title: t('assessment.phase.marketResearch.title'),
      description: t('assessment.phase.marketResearch.description'),
      icon: Search,
      color: "from-green-500 to-teal-500",
      duration: t('assessment.duration.2to3Weeks'),
      category: t('assessment.category.foundation'),
      component: MarketResearchTools,
    },
    {
      id: "business_pillars",
      title: t('assessment.phase.businessPillars.title'),
      description: t('assessment.phase.businessPillars.description'),
      icon: Building,
      color: "from-purple-500 to-pink-500",
      duration: t('assessment.duration.1to2Weeks'),
      category: t('assessment.category.foundation'),
      component: BusinessPillarsPlanning,
    },
    {
      id: "product_concept_testing",
      title: t('assessment.phase.productConcept.title'),
      description: t('assessment.phase.productConcept.description'),
      icon: TestTube,
      color: "from-yellow-500 to-orange-500",
      duration: t('assessment.duration.2to4Weeks'),
      category: t('assessment.category.implementation'),
      component: ProductConceptTesting,
    },
    {
      id: "business_development",
      title: t('assessment.phase.businessDevelopment.title'),
      description: t('assessment.phase.businessDevelopment.description'),
      icon: Settings,
      color: "from-indigo-500 to-blue-500",
      duration: t('assessment.duration.1to2Weeks'),
      category: t('assessment.category.implementation'),
      component: BusinessDevelopmentDecisionMaking,
    },
    {
      id: "business_prototype_testing",
      title: t('assessment.phase.prototypeTesting.title'),
      description: t('assessment.phase.prototypeTesting.description'),
      icon: Rocket,
      color: "from-red-500 to-pink-500",
      duration: t('assessment.duration.3to6Weeks'),
      category: t('assessment.category.implementation'),
      component: BusinessPrototypeTesting,
    },
  ];

  // Sync when context currentPhase changes (e.g. phase form "Next" button calls updatePhase).
  // Guard: if the requested phase is locked, show lock screen instead of opening it.
  useEffect(() => {
    if (initRef.current && currentPhase !== selectedPhase && currentPhase !== null) {
      if (!isPhaseAccessible(phaseGates, currentPhase, gatesLoaded)) {
        setBlockedPhaseId(currentPhase);
        // Do not call openPhase — selectedPhase stays on the previous (accessible) phase
        return;
      }
      openPhase(currentPhase);
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentPhase]);

  const currentPhaseIndex = phases.findIndex((p) => p.id === selectedPhase);
  const currentPhaseData = phases[currentPhaseIndex];
  const CurrentComponent = currentPhaseData?.component;
  const phaseHeadingRef = useRef(null);

  /**
   * handlePhaseSelect — the ONE gate for all phase navigation.
   * Called from: phase card grid, sticky segment bar, any CTA.
   * Locked phases show PhaseGate instead of opening the form.
   */
  const handlePhaseSelect = (phaseId) => {
    if (!isPhaseAccessible(phaseGates, phaseId, gatesLoaded)) {
      setBlockedPhaseId(phaseId);
      // Do NOT write to selectedPhase, context, or localStorage
      return;
    }
    setBlockedPhaseId(null);
    openPhase(phaseId);
  };

  const handleBackToPhases = () => {
    setSelectedPhase(null);
    setBlockedPhaseId(null);
    updatePhase(null);
    localStorage.removeItem('cp_selected_phase');
  };

  // Focus phase heading when a phase is selected
  useEffect(() => {
    if (CurrentComponent && phaseHeadingRef.current) {
      phaseHeadingRef.current.focus();
    }
  }, [CurrentComponent, selectedPhase]);

  const calculateProgress = () => {
    // T4: Only VALIDATED_COMPLETE counts as completed progress.
    // DRAFT_COMPLETE = form done, evidence pending — shown as draft (amber), not completed (green).
    // Use canonical phaseSummary from backend if available.
    if (phaseSummary?.validated_complete_count !== undefined) {
      return Math.round((phaseSummary.validated_complete_count / (phases.length || 7)) * 100);
    }
    const completed = phases.filter(p => phaseGates[p.id]?.status === 'VALIDATED_COMPLETE').length;
    return Math.round((completed / phases.length) * 100);
  };

  const liveRevokedPhaseId = selectedPhase
    && !isPhaseAccessible(phaseGates, selectedPhase, gatesLoaded)
      ? selectedPhase
      : null;
  const activeBlockedPhaseId = blockedPhaseId || liveRevokedPhaseId;

  // --- BLOCKED phase: show PhaseGate lock screen ---
  if (activeBlockedPhaseId) {
    return (
      <div className="flex flex-col min-h-screen bg-gray-950">
        <PhaseGate
          phaseId={activeBlockedPhaseId}
          progress={phaseGates[activeBlockedPhaseId]?.progress_percentage || 0}
          getProgress={(id) => phaseGates[id]?.progress_percentage || 0}
          onBack={handleBackToPhases}
          onSelectPhase={handlePhaseSelect}
        />
      </div>
    );
  }

  // Phase selected — render AssessmentShell directly, no outer wrappers
  if (CurrentComponent) {
    const Icon = currentPhaseData.icon;
    return (
      <div className="flex flex-col min-h-screen bg-gray-950">
        {/* ── Unified phase progress track ── */}
        <div className="sticky top-0 z-30 bg-black/80 backdrop-blur-md border-b border-gray-800/40 px-4 py-3">
          <div className="max-w-5xl mx-auto flex items-center gap-0">
            {/* Back */}
            <button
              type="button"
              onClick={handleBackToPhases}
              className="flex-shrink-0 flex items-center gap-1.5 text-xs text-gray-500 hover:text-cyan-400 transition-colors mr-4"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span className="hidden sm:inline font-medium">{t('assessment.all')}</span>
            </button>

            {/* Phase segments — all 7 */}
            <div className="flex items-center flex-1 overflow-x-auto min-w-0 gap-0">
              {phases.map((p, i) => {
                const isActive = p.id === selectedPhase;
                // T1-fix: canonical split — VALIDATED_COMPLETE = green done, DRAFT_COMPLETE = amber needs evidence
                const isValidated = phaseGates[p.id]?.status === 'VALIDATED_COMPLETE';
                const isDraft = phaseGates[p.id]?.status === 'DRAFT_COMPLETE';
                const isSegmentLocked = !isPhaseAccessible(phaseGates, p.id, gatesLoaded);
                const PhaseIcon = p.icon;
                const phaseProgress = phaseGates[p.id]?.progress_percentage || 0;
                return (
                  <React.Fragment key={p.id}>
                    {i > 0 && (
                      <div className={`h-px w-4 flex-shrink-0 transition-colors ${
                        isValidated ? 'bg-emerald-500/40' : isDraft ? 'bg-amber-500/30' : 'bg-gray-800'
                      }`} />
                    )}
                    <button
                      type="button"
                      title={isSegmentLocked ? t('assessment.lockedTitle', { phase: p.title }) : p.title}
                      aria-label={isSegmentLocked ? t('assessment.lockedLabel', { phase: p.title }) : p.title}
                      aria-disabled={isSegmentLocked}
                      onClick={() => handlePhaseSelect(p.id)}
                      className={`group flex-shrink-0 flex flex-col items-start px-2.5 py-1.5 rounded-xl transition-all duration-200 ${
                        isSegmentLocked
                          ? 'opacity-50 cursor-pointer border border-transparent'
                          : isActive
                          ? 'bg-cyan-500/10 border border-cyan-500/25'
                          : isValidated
                          ? 'hover:bg-emerald-500/5 border border-transparent'
                          : isDraft
                          ? 'hover:bg-amber-500/5 border border-transparent'
                          : 'hover:bg-gray-900 border border-transparent'
                      }`}
                    >
                      {/* Icon + label row */}
                      <div className="flex items-center gap-1.5 mb-1.5">
                        {isSegmentLocked ? (
                          <div className="h-3 w-3 rounded-full border border-gray-700 flex-shrink-0 flex items-center justify-center">
                            <span className="text-[6px] text-gray-600">🔒</span>
                          </div>
                        ) : isValidated ? (
                          <CheckCircle className="h-3 w-3 text-emerald-400 flex-shrink-0" />
                        ) : isDraft ? (
                          <CheckCircle className="h-3 w-3 text-amber-400 flex-shrink-0" />
                        ) : isActive ? (
                          <div className="h-3 w-3 rounded-full bg-cyan-500/30 border border-cyan-500 flex items-center justify-center flex-shrink-0">
                            <div className="h-1.5 w-1.5 rounded-full bg-cyan-400" />
                          </div>
                        ) : (
                          <div className="h-3 w-3 rounded-full border border-gray-700 flex-shrink-0" />
                        )}
                        <span className={`text-[11px] font-medium whitespace-nowrap transition-colors ${
                          isSegmentLocked ? 'text-gray-700' :
                          isActive ? 'text-cyan-400' :
                          isValidated ? 'text-emerald-400/70' :
                          isDraft ? 'text-amber-400/70' :
                          'text-gray-600 group-hover:text-gray-400'
                        }`}>
                          {p.title}
                        </span>
                      </div>
                      {/* Fill bar */}
                      <div className="w-full h-0.5 bg-gray-800 rounded-full overflow-hidden">
                        <div
                          className={`h-full rounded-full transition-all duration-500 ${
                            isValidated
                              ? 'bg-emerald-500/70'
                              : isDraft
                              ? 'bg-amber-500/50'
                              : isActive
                              ? 'bg-gradient-to-r from-cyan-500 to-purple-500'
                              : 'bg-transparent'
                          }`}
                          style={{ width: (isValidated || isDraft) ? '100%' : isActive ? `${Math.max(phaseProgress, 4)}%` : '0%' }}
                        />
                      </div>
                    </button>
                  </React.Fragment>
                );
              })}
            </div>
          </div>
        </div>

        {unknownSlug && (
          <div className="px-6 py-2 text-sm text-red-400 bg-red-500/10 border-b border-red-500/20">
            {t('assessment.unknownSegment', { segment: params.slug })}{' '}
            <button className="underline" onClick={handleBackToPhases}>{t('assessment.returnAll')}</button>
          </div>
        )}

        <div className="flex-1">
          {assessmentHydration.status === 'ready' ? (
            <React.Suspense fallback={
            <div className="min-h-[60vh] bg-gray-950 flex items-center justify-center">
              <div className="animate-pulse text-sm text-gray-600">{t('assessment.loading')}</div>
            </div>
          }>
            <CurrentComponent onContinueToNextPhase={() => handlePhaseSelect('idea_discovery')} />
            </React.Suspense>
          ) : assessmentHydration.status === 'error' ? (
            <section
              role="alert"
              className="flex min-h-[60vh] flex-col items-center justify-center gap-4 bg-gray-950 px-6 text-center"
            >
              <AlertTriangle className="h-8 w-8 text-amber-400" />
              <div className="max-w-lg">
                <h2 className="text-lg font-semibold text-white">
                  {t('assessment.hydration.errorTitle')}
                </h2>
                <p className="mt-2 text-sm text-gray-400">
                  {t('assessment.hydration.errorDescription')}
                </p>
              </div>
              <button
                type="button"
                onClick={retryAssessmentHydration}
                className="inline-flex items-center gap-2 rounded-lg border border-amber-400/30 bg-amber-400/10 px-4 py-2 text-sm font-medium text-amber-200 transition-colors hover:bg-amber-400/15"
              >
                <RefreshCw className="h-4 w-4" />
                {t('assessment.hydration.retry')}
              </button>
            </section>
          ) : (
            <div
              role="status"
              aria-live="polite"
              className="flex min-h-[60vh] items-center justify-center gap-3 bg-gray-950 px-6 text-sm text-gray-400"
            >
              <Loader2 className="h-5 w-5 animate-spin text-cyan-400" />
              {t('assessment.hydration.loading')}
            </div>
          )}
        </div>
      </div>
    );
  }

  // No phase selected — dark phase picker
  return (
    <div className="min-h-screen bg-black text-white">
      <div className="container mx-auto px-6 py-12">
        {unknownSlug && (
          <div className="mb-6 p-4 border border-red-500/30 bg-red-500/10 rounded-xl text-sm text-red-400">
            {t('assessment.unknownAssessmentSegment', { segment: params.slug })}{' '}
            <button className="underline" onClick={() => { setSelectedPhase(null); }}>
              {t('assessment.returnAll')}
            </button>
          </div>
        )}

        {/* Header */}
        <div className="text-center mb-12">
          <div className="inline-block px-4 py-1 rounded-full bg-cyan-500/10 border border-cyan-500/30 mb-4">
            <span className="text-cyan-400 text-sm uppercase tracking-widest">{t('assessment.framework')}</span>
          </div>
          <h1 className="text-4xl font-bold text-white mb-3">{t('assessment.chooseStage')}</h1>
          <p className="text-gray-500 text-lg max-w-xl mx-auto">
            {t('assessment.chooseDescription')}
          </p>
        </div>

        {/* Overall progress bar */}
        <div className="max-w-xl mx-auto mb-10 flex items-center gap-4">
          <span className="text-sm text-gray-500 whitespace-nowrap">{t('assessment.overallProgress')}</span>
          <div className="flex-1 h-1.5 bg-gray-800 rounded-full overflow-hidden">
            <div
              className="h-full bg-gradient-to-r from-cyan-500 to-purple-500 rounded-full transition-all duration-500"
              style={{ width: `${calculateProgress()}%` }}
            />
          </div>
          <span className="text-sm font-semibold text-cyan-400 whitespace-nowrap">{calculateProgress()}%</span>
        </div>

        {/* Phase cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-5">
          {phases.map((phase, index) => {
            const Icon = phase.icon;
            // T1-fix: canonical split — VALIDATED_COMPLETE = green done, DRAFT_COMPLETE = amber, BLOCKED = red locked
            const gateInfo = phaseGates[phase.id] || {};
            const isDraftComplete = gateInfo.status === 'DRAFT_COMPLETE';
            const isValidatedComplete = gateInfo.status === 'VALIDATED_COMPLETE';
            const isLocked = gateInfo.locked === true;

            return (
              <button
                key={phase.id}
                type="button"
                onClick={() => handlePhaseSelect(phase.id)}
                className={`relative overflow-hidden group text-left rounded-2xl border p-6 transition-all duration-300 hover:scale-[1.02] ${
                  isValidatedComplete
                    ? 'border-emerald-500/30 bg-gradient-to-br from-emerald-500/5 to-gray-900'
                    : isDraftComplete
                    ? 'border-amber-500/30 bg-gradient-to-br from-amber-500/5 to-gray-900'
                    : isLocked
                    ? 'border-red-500/20 bg-gradient-to-br from-red-500/5 to-gray-900 opacity-70'
                    : 'border-gray-800 bg-gradient-to-br from-gray-900 to-black hover:border-cyan-500/40'
                }`}
              >
                <div className={`absolute inset-0 bg-gradient-to-br ${phase.color} opacity-0 group-hover:opacity-5 transition-opacity rounded-2xl`} />
                <div className="relative">
                  <div className="flex items-start justify-between mb-4">
                    <div className={`p-2.5 rounded-xl bg-gradient-to-br ${phase.color} shadow-lg`}>
                      <Icon className="h-5 w-5 text-white" />
                    </div>
                    <div className="flex items-center gap-2">
                      {isValidatedComplete && <CheckCircle className="h-4 w-4 text-emerald-400" />}
                      {isDraftComplete && <CheckCircle className="h-4 w-4 text-amber-400" />}
                      {isLocked && <span className="text-[10px] font-bold text-red-400 bg-red-500/10 border border-red-500/20 px-1.5 py-0.5 rounded-full">{t('assessment.locked')}</span>}
                      <span className="text-xs text-gray-600 font-medium">{t('assessment.stageNumber', { number: index + 1 })}</span>
                    </div>
                  </div>
                  <h3 className="font-semibold text-white mb-1.5 text-sm">{phase.title}</h3>
                  <p className="text-xs text-gray-500 leading-relaxed mb-4">{phase.description}</p>
                  {isLocked && gateInfo.lock_reason && (
                    <p className="text-[11px] text-red-400/80 mb-2 leading-relaxed">{gateInfo.lock_reason.slice(0, 90)}{gateInfo.lock_reason.length > 90 ? '…' : ''}</p>
                  )}
                  {isDraftComplete && gateInfo.validation_missing?.length > 0 && (
                    <p className="text-[11px] text-amber-400/80 mb-2 leading-relaxed">⚠ {gateInfo.validation_missing[0]}</p>
                  )}
                  <div className="flex items-center justify-between">
                    <span className="text-xs text-gray-600">{phase.duration}</span>
                    <span className={`text-xs font-medium ${
                      isValidatedComplete ? 'text-emerald-400'
                      : isDraftComplete ? 'text-amber-400'
                      : isLocked ? 'text-red-400'
                      : 'text-cyan-400 group-hover:text-cyan-300'
                    }`}>
                      {isValidatedComplete ? t('assessment.completed') : isDraftComplete ? t('assessment.draftEvidence') : isLocked ? t('assessment.lockedIcon') : t('assessment.start')}
                    </span>
                  </div>
                </div>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
};

function PublicRoute({ children }) {
  const location = useLocation();
  const {
    isAuthenticated,
    isLoading,
    retrySessionVerification,
    sessionVerificationError,
  } = useAuth();
  if (isLoading) return null;
  if (sessionVerificationError) {
    return <SessionVerificationUnavailable onRetry={retrySessionVerification} />;
  }
  // LoginPage owns post-submit onboarding and return-path navigation. Letting
  // this wrapper redirect as soon as AuthContext updates races that in-flight
  // work and can remount an invitation acceptance before its response settles.
  if (location.pathname === '/login') return children;
  if (isAuthenticated && hasPendingWorkspaceInvitation()) {
    return <Navigate to="/workspaces/invitations/accept" replace />;
  }
  if (isAuthenticated) return <Navigate to="/dashboard" replace />;
  return children;
}

function SessionVerificationUnavailable({ onRetry }) {
  const { t } = useI18n();
  return (
    <main className="flex min-h-screen items-center justify-center bg-[#0a0a0f] px-4 text-white">
      <section className="w-full max-w-md rounded-2xl border border-amber-500/25 bg-amber-500/[0.06] p-6" aria-labelledby="session-check-error" role="alert">
        <h1 id="session-check-error" className="text-lg font-semibold">{t('auth.sessionCheck.title')}</h1>
        <p className="mt-2 text-sm leading-6 text-slate-300">{t('auth.sessionCheck.description')}</p>
        <button type="button" onClick={onRetry} className="mt-5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold hover:bg-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-300">
          {t('common.tryAgain')}
        </button>
      </section>
    </main>
  );
}

function hasPendingDeletionRecovery() {
  const endedSession = createDeletionSessionBinding(null, { token: null });
  return Boolean(readDeletionOperationId(endedSession));
}

function PublicNonProductionLayout() {
  return (
    <div className="min-h-screen bg-[#0a0a0f]">
      <NonProductionBanner />
      <Outlet />
    </div>
  );
}

function OnboardingGate({ children }) {
  const location = useLocation();
  const { t } = useI18n();
  const [status, setStatus] = useState('checking');
  const previousPath = useRef(null);
  const checkSequence = useRef(0);
  const leavingOnboarding = previousPath.current === '/onboarding' && location.pathname !== '/onboarding';

  const checkOnboarding = useCallback(async () => {
    const sequence = checkSequence.current + 1;
    checkSequence.current = sequence;
    setStatus('checking');
    const nextStatus = await loadOnboardingStatus();
    if (sequence === checkSequence.current) setStatus(nextStatus);
  }, []);

  useEffect(() => {
    checkOnboarding();
  }, [checkOnboarding]);

  useEffect(() => {
    const needsCheck = previousPath.current === '/onboarding' && location.pathname !== '/onboarding';
    previousPath.current = location.pathname;
    if (needsCheck) checkOnboarding();
  }, [checkOnboarding, location.pathname]);

  if (status === 'checking' || leavingOnboarding) {
    return <div className="min-h-screen bg-[#0a0a0f]" role="status" aria-live="polite" aria-busy="true"><span className="sr-only">{t('onboarding.checking')}</span></div>;
  }
  if (status === ONBOARDING_STATUS.UNKNOWN) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#0a0a0f] px-4 text-white">
        <section className="w-full max-w-md rounded-2xl border border-amber-500/25 bg-amber-500/[0.06] p-6" aria-labelledby="onboarding-check-error">
          <h1 id="onboarding-check-error" className="text-lg font-semibold">{t('onboarding.checkFailed.title')}</h1>
          <p className="mt-2 text-sm leading-6 text-slate-300">{t('onboarding.checkFailed.description')}</p>
          <button type="button" onClick={checkOnboarding} className="mt-5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold hover:bg-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-300">
            {t('common.tryAgain')}
          </button>
        </section>
      </main>
    );
  }
  if (status === ONBOARDING_STATUS.INCOMPLETE && location.pathname !== '/onboarding') {
    return <Navigate to="/onboarding" replace state={{ from: location.pathname }} />;
  }
  if (status === ONBOARDING_STATUS.COMPLETE && location.pathname === '/onboarding') {
    return <Navigate to="/dashboard" replace />;
  }
  return children;
}

// Layout wrapper for all authenticated routes — sidebar + outlet
function AuthenticatedLayout() {
  const {
    isAuthenticated,
    isLoading,
    retrySessionVerification,
    sessionVerificationError,
  } = useAuth();
  if (isLoading) {
    return (
      <div className="min-h-screen bg-[#0a0a0f] flex items-center justify-center">
        <div className="text-slate-500 text-sm animate-pulse">Loading…</div>
      </div>
    );
  }
  if (sessionVerificationError) {
    return <SessionVerificationUnavailable onRetry={retrySessionVerification} />;
  }
  if (!isAuthenticated) {
    return <Navigate
      to={readDeletionReceipt() || hasPendingDeletionRecovery() ? "/account-deleted" : "/"}
      replace
    />;
  }
  return (
    <OnboardingGate>
      <VentureStateProvider>
        <div className="flex min-h-screen bg-[#0a0a0f]">
          <SideNav />
          <main className="flex-1 min-w-0 overflow-auto">
            <NonProductionBanner withSidebarOffset />
            <GlobalPlatformAlerts />
            <PhaseCompletionPanel />
            <Outlet />
          </main>
        </div>
      </VentureStateProvider>
    </OnboardingGate>
  );
}

function App() {
  return (
    <AuthProvider>
      <I18nProvider>
        <AssessmentProvider>
          <NavigationProvider>
            <Router>
            <React.Suspense fallback={
              <div className="min-h-screen bg-[#0a0a0f] flex items-center justify-center">
                <div className="text-slate-500 text-sm animate-pulse">Loading Changepreneurship...</div>
              </div>
            }>
            <Routes>
              {/* Public routes */}
              <Route element={<PublicNonProductionLayout />}>
                <Route path="/" element={<PublicRoute><LandingPage /></PublicRoute>} />
                <Route path="/resources" element={<ProjectResourcesPage />} />
                <Route path="/login" element={<PublicRoute><LoginPage /></PublicRoute>} />
                <Route path="/workspaces/invitations/accept" element={<WorkspaceInvitationPage storageKey={WORKSPACE_INVITATION_STORAGE_KEY} />} />
                <Route path="/account-deleted" element={<AccountDeletionConfirmationPage />} />
              </Route>

              {/* Authenticated routes — sidebar layout */}
              <Route element={<AuthenticatedLayout />}>
                <Route path="/dashboard" element={<UnifiedDashboard />} />
                <Route path="/assessment" element={<AssessmentPage />} />
                <Route path="/assessment/:slug" element={<AssessmentPage />} />
                <Route path="/venture-profile" element={<VentureProfilePage />} />
                <Route path="/action-center" element={<ActionCenterPage />} />
                <Route path="/ai-insights" element={<AIInsightsPage />} />
                <Route path="/ai-insights/recommendations" element={<AIInsightsPage />} />
                <Route path="/strategy-engine" element={<StrategyEnginePage />} />
                <Route path="/venture-builder" element={<VentureBuilderPage />} />
                <Route path="/evidence-ledger" element={<EvidenceLedgerPage />} />{/* Sprint E3 */}
                <Route path="/mvp-action-review" element={
                  <React.Suspense fallback={<div className="p-8 text-slate-500">Loading MVP action review...</div>}>
                    <MVPActionReviewPage />
                  </React.Suspense>
                } />
              <Route path="/graduation" element={<GraduationPage />} />{/* Sprint P5 */}
              <Route path="/mode/:mode" element={<OperatingModePage />} />{/* Sprint P5 */}
              <Route path="/post-journey" element={<PostJourneyCockpitPage />} />{/* P0 post-journey */}
                <Route path="/account-settings" element={<AccountSettingsPage />} />
                <Route path="/connected-accounts" element={<ConnectedAccountsPage />} />
                <Route path="/consent-settings" element={<ConsentSettingsPage />} />
                <Route path="/outcome-follow-up" element={<OutcomeFollowUpPage />} />
                <Route path="/financial-records" element={<FinancialRecordsPage />} />
                <Route path="/value-zone" element={<ValueZonePage />} />
                <Route path="/mind-mapping" element={<MindMappingPage />} />
                <Route path="/onboarding" element={<OnboardingPage />} />
                <Route path="/prepare" element={<StabilizationTrackPage />} /> {/* TASK-09 */}
                <Route path="/welcome-back" element={<ReentryPage />} /> {/* TASK-05 */}
                <Route path="/assumptions" element={<AssumptionTrackerPage />} /> {/* TASK-03 */}
                <Route path="/venture-environment" element={<VentureEnvironmentPage />} /> {/* TASK-07 */}
                {/* Founder-facing Analytics was retired with its navigation item; no admin role exists. */}
                <Route path="/pivot-or-close" element={<ClosurePivotPage />} /> {/* TASK-19 */}
                <Route path="/get-professional-help" element={<ProfessionalReferralPage />} /> {/* TASK-21 */}
                <Route path="/pricing" element={<PricingPage />} /> {/* TASK-17 */}
                <Route path="/billing" element={<BillingPage />} /> {/* TASK-17 */}
                <Route path="/privacy" element={<PrivacyPage />} /> {/* S11-1 */}
                <Route path="/notifications" element={<NotificationInboxPage />} />
                <Route path="/help" element={<HelpCenterPage />} />
                <Route path="/workspaces" element={<WorkspaceTeamPage />} />
                <Route path="/profile" element={<ProfileSettings />} />
                <Route path="/assessment-history" element={<AssessmentHistory />} />
                {/* Legacy redirects */}
                <Route path="/actions" element={<Navigate to="/action-center" replace />} />
                <Route path="/routing" element={<Navigate to="/strategy-engine" replace />} />
                <Route path="/profile/connections" element={<Navigate to="/connected-accounts" replace />} />
                <Route path="/settings/account" element={<Navigate to="/account-settings" replace />} />
                <Route path="/dashboard/executive-summary" element={<Navigate to="/ai-insights" replace />} />
                <Route path="/user-dashboard" element={<Navigate to="/dashboard" replace />} />
                <Route path="/ai-recommendations" element={<Navigate to="/ai-insights" replace />} />
              </Route>

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
            </React.Suspense>
            </Router>
          </NavigationProvider>
        </AssessmentProvider>
      </I18nProvider>
    </AuthProvider>
  );
}

export default App;
