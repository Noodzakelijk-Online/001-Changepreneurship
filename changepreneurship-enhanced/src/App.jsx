import React, { useCallback, useEffect, useState, useRef } from "react";
import {
  createBrowserRouter,
  RouterProvider,
  Routes,
  Route,
  Navigate,
  Outlet,
  useLocation,
  useNavigate,
  useParams,
} from "react-router";
import { phaseIdToAssessmentPath, slugToPhaseId } from './lib/assessmentPhases.js';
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
import { prefetchCriticalRoutesOnIdle } from './lib/routePrefetch.js';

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
import { ThemeProvider } from "./contexts/ThemeContext.jsx";
import { AuthProvider } from "./contexts/AuthContext";
import { I18nProvider, useI18n } from './contexts/I18nContext.jsx';
import { VentureStateProvider } from "./contexts/VentureStateContext.jsx"; // Sprint E5
import {
  AssessmentProvider,
  useAssessment,
} from "./contexts/AssessmentContext";
import { useVentureState } from "./contexts/VentureStateContext"; // Sprint E5 (phase card locks)

// Components
const FounderReadinessStep0 = React.lazy(() => import('./components/assessment/FounderReadinessStep0'));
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
import WorkspaceHeader from "./components/layout/WorkspaceHeader.jsx";
import JourneyOverview from "./components/assessment/JourneyRoadmap.jsx";
import JourneyStageStrip from "./components/assessment/JourneyStageStrip.jsx";
import GlobalPlatformAlerts from "./components/layout/GlobalPlatformAlerts.jsx";
import NonProductionBanner from "./components/layout/NonProductionBanner.jsx";
const VentureProfilePage = React.lazy(() => import('./pages/VentureProfilePage.jsx'));
const ActionCenterPage = React.lazy(() => import('./pages/ActionCenterPage.jsx'));
const StrategyEnginePage = React.lazy(() => import('./pages/StrategyEnginePage.jsx'));
const VentureBuilderPage = React.lazy(() => import('./pages/VentureBuilderPage.jsx'));
const VentureBlueprintPage = React.lazy(() => import('./pages/VentureBlueprintPage.jsx'));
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
const PrivacyNoticePage = React.lazy(() => import('./pages/PrivacyNoticePage.jsx'));
const TermsPage = React.lazy(() => import('./pages/TermsPage.jsx'));
const ResetPasswordPage = React.lazy(() => import('./pages/ResetPasswordPage.jsx'));
const VerifyEmailPage = React.lazy(() => import('./pages/VerifyEmailPage.jsx'));
const PublicValidationSurveyPage = React.lazy(() => import('./pages/PublicValidationSurveyPage.jsx'));
const SharedDeliverablePage = React.lazy(() => import('./pages/SharedDeliverablePage.jsx'));
const AccountDeletionConfirmationPage = React.lazy(() => import('./pages/AccountDeletionConfirmationPage.jsx'));
const NotificationInboxPage = React.lazy(() => import('./pages/NotificationInboxPage.jsx'));
const HelpCenterPage = React.lazy(() => import('./pages/HelpCenterPage.jsx'));
const WorkspaceTeamPage = React.lazy(() => import('./pages/WorkspaceTeamPage.jsx'));
const WorkspaceInvitationPage = React.lazy(() => import('./pages/WorkspaceInvitationPage.jsx'));
const VADashboardPage = React.lazy(() => import('./pages/VADashboardPage.jsx'));
const StartupToolkitPage = React.lazy(() => import('./pages/StartupToolkitPage.jsx'));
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
  const { phaseGates } = useVentureState(); // Sprint E5 / VSA: single source of truth
  const [selectedPhase, setSelectedPhase] = useState(null);
  const [blockedPhaseId, setBlockedPhaseId] = useState(null);
  const [pendingRequestedPhaseId, setPendingRequestedPhaseId] = useState(null);
  const params = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const slugPhaseId = slugToPhaseId(params?.slug);
  const unknownSlug = params?.slug && !slugPhaseId;
  const requestedPhaseId = slugPhaseId || PHASE_NUMBER_TO_ID[Number.parseInt(new URLSearchParams(location.search).get('phase'), 10)] || null;

  // gatesLoaded = VentureState has returned at least one gate
  const gatesLoaded = Object.keys(phaseGates || {}).length > 0;

  // Stable helper: open a phase (no guard — caller must check access first)
  const openPhase = (phaseId) => {
    setSelectedPhase(phaseId);
    updatePhase(phaseId);
    try { localStorage.setItem('cp_selected_phase', phaseId); } catch (_) {}
    setBlockedPhaseId(null);
  };

  // --- Phase 1: Parse URL/slug into a pending requested phase (no side effects yet) ---
  useEffect(() => {
    setSelectedPhase(null);
    setBlockedPhaseId(null);
    setPendingRequestedPhaseId(null);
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
    updatePhase(null);
    try { localStorage.removeItem('cp_selected_phase'); } catch (_) {}
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [location.pathname, location.search]);

  // --- Phase 2: Resolve pending request once gates are loaded ---
  useEffect(() => {
    if (!pendingRequestedPhaseId) return;
    if (pendingRequestedPhaseId === 'founder_readiness_check') {
      openPhase('founder_readiness_check');
      setPendingRequestedPhaseId(null);
      return;
    }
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

  // A completion-triggered refresh can arrive after the founder clicks Next.
  // Reopen only the currently requested route, and only when canonical gates
  // actually permit it. A stale lock must not outlive the server's new state.
  useEffect(() => {
    if (!blockedPhaseId || requestedPhaseId !== blockedPhaseId || !gatesLoaded) return;
    if (isPhaseAccessible(phaseGates, blockedPhaseId, gatesLoaded)) {
      openPhase(blockedPhaseId);
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [blockedPhaseId, requestedPhaseId, gatesLoaded, phaseGates]);

  const phases = [
    {
      id: "self_discovery",
      title: t('assessment.phase.selfDiscovery.title'),
      description: t('assessment.phase.selfDiscovery.description'),
      icon: User,
      color: " ",
      duration: t('assessment.duration.60to90Minutes'),
      category: t('assessment.category.foundation'),
      component: Phase1Form,
    },
    {
      id: "idea_discovery",
      title: t('assessment.phase.ideaDiscovery.title'),
      description: t('assessment.phase.ideaDiscovery.description'),
      icon: Lightbulb,
      color: " ",
      duration: t('assessment.duration.90to120Minutes'),
      category: t('assessment.category.foundation'),
      component: IdeaDiscoveryAssessment,
    },
    {
      id: "market_research",
      title: t('assessment.phase.marketResearch.title'),
      description: t('assessment.phase.marketResearch.description'),
      icon: Search,
      color: " to-teal-500",
      duration: t('assessment.duration.2to3Weeks'),
      category: t('assessment.category.foundation'),
      component: MarketResearchTools,
    },
    {
      id: "business_pillars",
      title: t('assessment.phase.businessPillars.title'),
      description: t('assessment.phase.businessPillars.description'),
      icon: Building,
      color: " ",
      duration: t('assessment.duration.1to2Weeks'),
      category: t('assessment.category.foundation'),
      component: BusinessPillarsPlanning,
    },
    {
      id: "product_concept_testing",
      title: t('assessment.phase.productConcept.title'),
      description: t('assessment.phase.productConcept.description'),
      icon: TestTube,
      color: " ",
      duration: t('assessment.duration.2to4Weeks'),
      category: t('assessment.category.implementation'),
      component: ProductConceptTesting,
    },
    {
      id: "business_development",
      title: t('assessment.phase.businessDevelopment.title'),
      description: t('assessment.phase.businessDevelopment.description'),
      icon: Settings,
      color: " ",
      duration: t('assessment.duration.1to2Weeks'),
      category: t('assessment.category.implementation'),
      component: BusinessDevelopmentDecisionMaking,
    },
    {
      id: "business_prototype_testing",
      title: t('assessment.phase.prototypeTesting.title'),
      description: t('assessment.phase.prototypeTesting.description'),
      icon: Rocket,
      color: " ",
      duration: t('assessment.duration.3to6Weeks'),
      category: t('assessment.category.implementation'),
      component: BusinessPrototypeTesting,
    },
  ];

  // Form-completion actions also go through real navigation, so Back/Forward,
  // reload and unsaved-draft protection use the same route as the stage strip.
  const previousContextPhase = useRef(currentPhase);
  useEffect(() => {
    if (previousContextPhase.current !== currentPhase) {
      previousContextPhase.current = currentPhase;
      if (currentPhase && currentPhase !== selectedPhase) {
        const path = phaseIdToAssessmentPath(currentPhase);
        if (path) navigate(path);
      }
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentPhase]);

  const currentPhaseIndex = phases.findIndex((p) => p.id === selectedPhase);
  const currentPhaseData = phases[currentPhaseIndex];
  const CurrentComponent = currentPhaseData?.component;
  const phaseHeadingRef = useRef(null);

  /**
   * Every stage selection changes the URL. The pending-route resolver above
   * checks canonical access before mounting a form, including locked targets.
   */
  const handlePhaseSelect = (phaseId) => {
    const path = phaseIdToAssessmentPath(phaseId);
    if (path) navigate(path);
  };

  const handleBackToPhases = () => {
    navigate('/assessment');
  };

  // Focus phase heading when a phase is selected
  useEffect(() => {
    if (CurrentComponent && phaseHeadingRef.current) {
      phaseHeadingRef.current.focus();
    }
  }, [CurrentComponent, selectedPhase]);


  const liveRevokedPhaseId = selectedPhase
    && !isPhaseAccessible(phaseGates, selectedPhase, gatesLoaded)
      ? selectedPhase
      : null;
  const activeBlockedPhaseId = blockedPhaseId || liveRevokedPhaseId;

  // --- BLOCKED phase: show PhaseGate lock screen ---
  if (activeBlockedPhaseId) {
    return (
      <div className="flex flex-col min-h-screen bg-background">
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

  // Step 0 · Entrepreneurial Readiness Check (no assessmentHydration gate needed)
  if (selectedPhase === 'founder_readiness_check') {
    return (
      <div className="flex flex-col min-h-screen bg-background">
        <JourneyStageStrip selected={selectedPhase} gates={phaseGates} onSelect={handlePhaseSelect} onBack={handleBackToPhases} />
        <div className="flex-1">
          <React.Suspense fallback={
            <div className="min-h-[60vh] bg-background flex items-center justify-center">
              <div className="animate-pulse text-sm text-muted-foreground">{t('assessment.loading')}</div>
            </div>
          }>
            <FounderReadinessStep0 onContinueToStep1={() => navigate(phaseIdToAssessmentPath('self_discovery'))} />
          </React.Suspense>
        </div>
      </div>
    );
  }

  // Phase selected — render AssessmentShell directly, no outer wrappers
  if (CurrentComponent) {
    const Icon = currentPhaseData.icon;
    return (
      <div className="flex flex-col min-h-screen bg-background">
        <JourneyStageStrip selected={selectedPhase} gates={phaseGates} onSelect={handlePhaseSelect} onBack={handleBackToPhases} />

        {unknownSlug && (
          <div className="px-6 py-2 text-sm text-red-700 bg-red-500/10 border-b border-red-500/20">
            {t('assessment.unknownSegment', { segment: params.slug })}{' '}
            <button className="underline" onClick={handleBackToPhases}>{t('assessment.returnAll')}</button>
          </div>
        )}

        <div className="flex-1">
          {assessmentHydration.status === 'ready' ? (
            <React.Suspense fallback={
            <div className="min-h-[60vh] bg-background flex items-center justify-center">
              <div className="animate-pulse text-sm text-muted-foreground">{t('assessment.loading')}</div>
            </div>
          }>
            <CurrentComponent onContinueToNextPhase={destination => navigate(destination || phaseIdToAssessmentPath('idea_discovery'))} />
            </React.Suspense>
          ) : assessmentHydration.status === 'error' ? (
            <section
              role="alert"
              className="flex min-h-[60vh] flex-col items-center justify-center gap-4 bg-background px-6 text-center"
            >
              <AlertTriangle className="h-8 w-8 text-amber-800" />
              <div className="max-w-lg">
                <h2 className="text-lg font-semibold text-foreground">
                  {t('assessment.hydration.errorTitle')}
                </h2>
                <p className="mt-2 text-sm text-muted-foreground">
                  {t('assessment.hydration.errorDescription')}
                </p>
              </div>
              <button
                type="button"
                onClick={retryAssessmentHydration}
                className="inline-flex items-center gap-2 rounded-lg border border-amber-400/30 bg-amber-400/10 px-4 py-2 text-sm font-medium text-amber-800 transition-colors hover:bg-amber-400/15"
              >
                <RefreshCw className="h-4 w-4" />
                {t('assessment.hydration.retry')}
              </button>
            </section>
          ) : (
            <div
              role="status"
              aria-live="polite"
              className="flex min-h-[60vh] items-center justify-center gap-3 bg-background px-6 text-sm text-muted-foreground"
            >
              <Loader2 className="h-5 w-5 animate-spin text-primary" />
              {t('assessment.hydration.loading')}
            </div>
          )}
        </div>
      </div>
    );
  }

  return <JourneyOverview onSelect={handlePhaseSelect} notice={unknownSlug && (
    <div role="alert" className="mb-6 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
      {t('assessment.unknownAssessmentSegment', { segment: params.slug })}{' '}
      <button className="underline" onClick={handleBackToPhases}>{t('assessment.returnAll')}</button>
    </div>
  )} />;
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
  // The public website stays available after login; its CTA opens the tool.
  return children;
}

function SessionVerificationUnavailable({ onRetry }) {
  const { t } = useI18n();
  return (
    <main className="flex min-h-screen items-center justify-center bg-background px-4 text-foreground">
      <section className="w-full max-w-md rounded-2xl border border-amber-500/25 bg-amber-500/[0.06] p-6" aria-labelledby="session-check-error" role="alert">
        <h1 id="session-check-error" className="text-lg font-semibold">{t('auth.sessionCheck.title')}</h1>
        <p className="mt-2 text-sm leading-6 text-foreground">{t('auth.sessionCheck.description')}</p>
        <button type="button" onClick={onRetry} className="mt-5 rounded-lg bg-primary px-4 py-2 text-sm font-semibold hover:bg-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary">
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
    <div className="min-h-screen bg-background">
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
    return <div className="min-h-screen bg-background" role="status" aria-live="polite" aria-busy="true"><span className="sr-only">{t('onboarding.checking')}</span></div>;
  }
  if (status === ONBOARDING_STATUS.UNKNOWN) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-background px-4 text-foreground">
        <section className="w-full max-w-md rounded-2xl border border-amber-500/25 bg-amber-500/[0.06] p-6" aria-labelledby="onboarding-check-error">
          <h1 id="onboarding-check-error" className="text-lg font-semibold">{t('onboarding.checkFailed.title')}</h1>
          <p className="mt-2 text-sm leading-6 text-foreground">{t('onboarding.checkFailed.description')}</p>
          <button type="button" onClick={checkOnboarding} className="mt-5 rounded-lg bg-primary px-4 py-2 text-sm font-semibold hover:bg-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary">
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
  const { pathname } = useLocation();
  const focusedIntroduction = pathname === '/onboarding';
  const {
    isAuthenticated,
    isLoading,
    retrySessionVerification,
    sessionVerificationError,
  } = useAuth();
  useEffect(() => {
    prefetchCriticalRoutesOnIdle();
  }, []);

  if (isLoading) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center">
        <div className="text-muted-foreground text-sm animate-pulse">Loading…</div>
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
        <div className={'cp-app-shell' + (focusedIntroduction ? ' cp-focused-introduction' : '')}>
          <a className="cp-skip-link" href="#workspace-content">Skip to content / Naar de inhoud</a>
          {!focusedIntroduction && <SideNav />}
          <div id="workspace-content" role={focusedIntroduction ? undefined : 'main'} tabIndex={-1} className="cp-workspace-content">
            {!focusedIntroduction && <WorkspaceHeader />}
            <NonProductionBanner />
            <GlobalPlatformAlerts />
            <PhaseCompletionPanel />
            <React.Suspense fallback={
              <div className="flex min-h-[40vh] items-center justify-center p-8">
                <Loader2 className="h-5 w-5 animate-spin text-primary" />
              </div>
            }>
              <Outlet />
            </React.Suspense>
          </div>
        </div>
      </VentureStateProvider>
    </OnboardingGate>
  );
}

function ApplicationRoutes() {
  return (
            <React.Suspense fallback={
              <div className="min-h-screen bg-background flex items-center justify-center">
                <div className="text-muted-foreground text-sm animate-pulse">Loading Changepreneurship...</div>
              </div>
            }>
            <Routes>
              {/* Public routes */}
              <Route element={<PublicNonProductionLayout />}>
                <Route path="/" element={<PublicRoute><LandingPage /></PublicRoute>} />
                <Route path="/resources" element={<ProjectResourcesPage />} />
                <Route path="/login" element={<PublicRoute><LoginPage /></PublicRoute>} />
                <Route path="/pricing" element={<PricingPage />} />
                <Route path="/terms" element={<TermsPage />} />
                <Route path="/reset-password" element={<ResetPasswordPage />} />
                <Route path="/verify-email" element={<VerifyEmailPage />} />
                <Route path="/v/:slug" element={<PublicValidationSurveyPage />} />
                <Route path="/share/:token" element={<SharedDeliverablePage />} />
                <Route path="/privacy-notice" element={<PrivacyNoticePage />} />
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
                <Route path="/venture-blueprint" element={<VentureBlueprintPage />} />
                <Route path="/evidence-ledger" element={<EvidenceLedgerPage />} />{/* Sprint E3 */}
                <Route path="/mvp-action-review" element={
                  <React.Suspense fallback={<div className="p-8 text-muted-foreground">Loading MVP action review...</div>}>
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
                <Route path="/va-dashboard" element={<VADashboardPage />} />
                <Route path="/startup-toolkit" element={<StartupToolkitPage />} />
                {/* Legacy redirects */}
                <Route path="/actions" element={<Navigate to="/action-center" replace />} />
                <Route path="/routing" element={<Navigate to="/strategy-engine" replace />} />
                <Route path="/profile/connections" element={<Navigate to="/connected-accounts" replace />} />
                <Route path="/settings/account" element={<Navigate to="/account-settings" replace />} />
                <Route path="/dashboard/executive-summary" element={<Navigate to="/ai-insights" replace />} />
                <Route path="/user-dashboard" element={<Navigate to="/dashboard" replace />} />
                <Route path="/ai-recommendations" element={<Navigate to="/ai-insights" replace />} />
                <Route path="/system-health" element={<Navigate to="/va-dashboard" replace />} />
              </Route>

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
            </React.Suspense>
  );
}

// Existing route identities and auth/phase guards remain unchanged.
const appRouter = createBrowserRouter([{ path: '*', element: <ApplicationRoutes /> }]);

function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <I18nProvider>
          <AssessmentProvider>
            <NavigationProvider>
              <RouterProvider router={appRouter} />
            </NavigationProvider>
          </AssessmentProvider>
        </I18nProvider>
      </AuthProvider>
    </ThemeProvider>
  );
}

export default App;
