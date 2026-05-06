import React, { useEffect, useState, useRef } from "react";
import {
  BrowserRouter as Router,
  Routes,
  Route,
  Navigate,
  useParams,
  useLocation,
} from "react-router-dom";
import { slugToPhaseId } from './lib/assessmentPhases.js';
import { Button } from "@/components/ui/button.jsx";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card.jsx";
import { Progress } from "@/components/ui/progress.jsx";
import { Badge } from "@/components/ui/badge.jsx";
import {
  User,
  Lightbulb,
  Search,
  Building,
  ArrowRight,
  ArrowLeft,
  CheckCircle,
  Target,
  Heart,
  Brain,
  Compass,
  Star,
  TrendingUp,
  TestTube,
  Settings,
  Rocket,
  Menu,
} from "lucide-react";
import "./App.css";

// Navigation utilities
import { NavigationProvider } from "./contexts/NavigationContext.jsx";

// Contexts
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import {
  AssessmentProvider,
  useAssessment,
} from "./contexts/AssessmentContext";

// Components
import AppSidebar from "./components/layout/AppSidebar.jsx";
import PhaseGate from "./components/assessment/PhaseGate.jsx";
import usePhaseGates from "./hooks/usePhaseGates.js";
import OnboardingPage, { isOnboardingDone } from "./pages/OnboardingPage.jsx";
import GlobalPlatformAlerts from "./components/layout/GlobalPlatformAlerts.jsx";
const SelfDiscoveryAssessment = React.lazy(() => import('./components/assessment/SelfDiscoveryAssessment'));
const IdeaDiscoveryAssessment = React.lazy(() => import('./components/assessment/IdeaDiscoveryAssessment'));
const MarketResearchTools = React.lazy(() => import('./components/assessment/MarketResearchTools'));
const BusinessPillarsPlanning = React.lazy(() => import('./components/assessment/BusinessPillarsPlanning'));
const ProductConceptTesting = React.lazy(() => import('./components/assessment/ProductConceptTesting'));
const BusinessDevelopmentDecisionMaking = React.lazy(() => import('./components/assessment/BusinessDevelopmentDecisionMaking'));
const BusinessPrototypeTesting = React.lazy(() => import('./components/assessment/BusinessPrototypeTesting'));
const VentureProfilePage = React.lazy(() => import('./pages/VentureProfilePage.jsx'));
const StrategyEnginePage = React.lazy(() => import('./pages/StrategyEnginePage.jsx'));
const ConnectedAccountsPage = React.lazy(() => import('./pages/ConnectedAccountsPage.jsx'));
const AccountSettingsPage = React.lazy(() => import('./pages/AccountSettingsPage.jsx'));
const ConsentSettingsPage = React.lazy(() => import('./pages/ConsentSettingsPage.jsx'));
const ValueZonePage = React.lazy(() => import('./pages/ValueZonePage.jsx'));
const MindMappingPage = React.lazy(() => import('./pages/MindMappingPage.jsx'));
const ActionCenterPage = React.lazy(() => import('./pages/ActionCenterPage.jsx'));
import LandingPage from "./components/LandingPage";
import UnifiedDashboard from "./components/dashboard/UnifiedDashboard";
import ExecutiveSummaryDashboard from "./components/ExecutiveSummaryDashboard";
import ProfileSettings from "./components/ProfileSettings";
import AssessmentHistory from "./components/AssessmentHistory";
import PhasePage from "./pages/PhasePage.jsx";
import AIInsightsPage from "./pages/AIInsightsPage.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import PhaseCompletionPanel from "./components/assessment/PhaseCompletionPanel.jsx";

// slugToPhaseId now imported from central mapping

// ── AppShell: sidebar layout for authenticated pages ─────────────────────────
const NO_SIDEBAR_PATHS = ['/', '/login', '/onboarding'];

function AppShell({ children }) {
  const location = useLocation();
  const { isAuthenticated } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const showSidebar = isAuthenticated && !NO_SIDEBAR_PATHS.includes(location.pathname);

  // Close mobile sidebar on route change
  useEffect(() => { setSidebarOpen(false); }, [location.pathname]);

  if (!showSidebar) {
    return (
      <>
        <PhaseCompletionPanel />
        <GlobalPlatformAlerts />
        {children}
      </>
    );
  }

  return (
    <div className="flex h-screen overflow-hidden bg-[#0a0a0f]">
      {/* Desktop sidebar */}
      <div className="hidden lg:flex h-full">
        <AppSidebar />
      </div>

      {/* Mobile sidebar overlay */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="absolute inset-0 bg-black/60"
            onClick={() => setSidebarOpen(false)}
          />
          <div className="relative z-10 h-full">
            <AppSidebar onClose={() => setSidebarOpen(false)} />
          </div>
        </div>
      )}

      {/* Main content column */}
      <div className="flex flex-col flex-1 min-w-0 overflow-hidden">
        {/* Mobile top bar */}
        <div className="flex items-center gap-3 px-4 py-3 border-b border-white/5 lg:hidden shrink-0">
          <button
            onClick={() => setSidebarOpen(true)}
            className="text-slate-400 hover:text-white transition-colors"
            aria-label="Open navigation"
          >
            <Menu className="h-5 w-5" />
          </button>
          <span className="text-sm font-semibold text-white">Changepreneurship</span>
        </div>

        {/* Scrollable content */}
        <main className="flex-1 overflow-y-auto">
          <PhaseCompletionPanel />
          <GlobalPlatformAlerts />
          {children}
        </main>
      </div>
    </div>
  );
}

const AssessmentPage = () => {
  const { assessmentData, updatePhase, currentPhase } = useAssessment();
  const [selectedPhase, setSelectedPhase] = useState(null);
  const params = typeof useParams === 'function' ? useParams() : {};
  const slugPhaseId = slugToPhaseId(params?.slug);
  const unknownSlug = params?.slug && !slugPhaseId;

  // ── Phase gate enforcement ────────────────────────────────────────────────
  const { isAccessible, getStatus, getProgress, loading: gatesLoading } = usePhaseGates();

  const initRef = useRef(false);
  useEffect(() => {
    if (initRef.current) return; // only run once
    initRef.current = true;
    if (slugPhaseId) {
      setSelectedPhase(slugPhaseId);
      updatePhase(slugPhaseId);
      localStorage.setItem('cp_selected_phase', slugPhaseId);
      return;
    }
    const urlParams = new URLSearchParams(window.location.search);
    const phaseParam = urlParams.get("phase");
    if (phaseParam) {
      const phaseNumber = parseInt(phaseParam);
      const phaseIds = [
        "self_discovery",
        "idea_discovery",
        "market_research",
        "business_pillars",
        "product_concept_testing",
        "business_development",
        "business_prototype_testing",
      ];
      if (phaseNumber >= 1 && phaseNumber <= phaseIds.length) {
        const phaseId = phaseIds[phaseNumber - 1];
        setSelectedPhase(phaseId);
        updatePhase(phaseId);
        localStorage.setItem('cp_selected_phase', phaseId);
        return;
      }
    }
    // Only restore from localStorage if we arrived via a direct URL slug above.
    // At plain /assessment we always show the picker so the user can choose.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const phases = [
    {
      id: "self_discovery",
      title: "Self Discovery",
      description:
        "Understand your entrepreneurial personality and motivations",
      icon: User,
      color: "from-orange-500 to-red-500",
      duration: "60-90 minutes",
      category: "Foundation & Strategy",
      component: SelfDiscoveryAssessment,
    },
    {
      id: "idea_discovery",
      title: "Idea Discovery",
      description: "Transform insights into concrete business opportunities",
      icon: Lightbulb,
      color: "from-blue-500 to-purple-500",
      duration: "90-120 minutes",
      category: "Foundation & Strategy",
      component: IdeaDiscoveryAssessment,
    },
    {
      id: "market_research",
      title: "Market Research",
      description: "Validate assumptions and understand competitive dynamics",
      icon: Search,
      color: "from-green-500 to-teal-500",
      duration: "2-3 weeks",
      category: "Foundation & Strategy",
      component: MarketResearchTools,
    },
    {
      id: "business_pillars",
      title: "Business Pillars",
      description: "Define foundational elements for strategic planning",
      icon: Building,
      color: "from-purple-500 to-pink-500",
      duration: "1-2 weeks",
      category: "Foundation & Strategy",
      component: BusinessPillarsPlanning,
    },
    {
      id: "product_concept_testing",
      title: "Product Concept Testing",
      description: "Validate product concepts with real customer feedback",
      icon: TestTube,
      color: "from-yellow-500 to-orange-500",
      duration: "2-4 weeks",
      category: "Implementation & Testing",
      component: ProductConceptTesting,
    },
    {
      id: "business_development",
      title: "Business Development",
      description: "Strategic decision-making and resource optimization",
      icon: Settings,
      color: "from-indigo-500 to-blue-500",
      duration: "1-2 weeks",
      category: "Implementation & Testing",
      component: BusinessDevelopmentDecisionMaking,
    },
    {
      id: "business_prototype_testing",
      title: "Business Prototype Testing",
      description:
        "Complete business model validation in real market conditions",
      icon: Rocket,
      color: "from-red-500 to-pink-500",
      duration: "3-6 weeks",
      category: "Implementation & Testing",
      component: BusinessPrototypeTesting,
    },
  ];

  // Sync only when context changes explicitly and not during initial mount
  useEffect(() => {
    if (initRef.current && currentPhase !== selectedPhase) {
      setSelectedPhase(currentPhase);
    }
  }, [currentPhase]);

  const currentPhaseIndex = phases.findIndex((p) => p.id === selectedPhase);
  const currentPhaseData = phases[currentPhaseIndex];
  const CurrentComponent = currentPhaseData?.component;
  const phaseHeadingRef = useRef(null);

  const handlePhaseSelect = (phaseId) => {
    // Always allow selection — gate is shown as a screen, not silent block
    setSelectedPhase(phaseId);
    updatePhase(phaseId);
    localStorage.setItem('cp_selected_phase', phaseId);
  };

  const handleBackToPhases = () => {
    setSelectedPhase(null);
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
    const completedPhases = phases.filter(
      (phase) => assessmentData[phase.id]?.completed || getStatus(phase.id) === 'COMPLETED'
    ).length;
    return Math.round((completedPhases / phases.length) * 100);
  };

  // Phase selected — render AssessmentShell directly, no outer wrappers
  if (CurrentComponent || (selectedPhase && !isAccessible(selectedPhase))) {
    // ── Phase gate check ────────────────────────────────────────────────────
    // If the selected phase is locked, show the gate blocker instead of the assessment.
    if (selectedPhase && !isAccessible(selectedPhase)) {
      return (
        <div className="flex flex-col min-h-screen bg-gray-950">
          <PhaseGate
            phaseId={selectedPhase}
            getProgress={getProgress}
            onBack={handleBackToPhases}
          />
        </div>
      );
    }

    const Icon = currentPhaseData.icon;
    return (
      <div className="flex flex-col min-h-screen bg-gray-950">
        {/* ── Unified phase progress track ── */}
        <div className="sticky top-16 z-30 bg-black/80 backdrop-blur-md border-b border-gray-800/40 px-4 py-3">
          <div className="max-w-5xl mx-auto flex items-center gap-0">
            {/* Back */}
            <button
              type="button"
              onClick={handleBackToPhases}
              className="flex-shrink-0 flex items-center gap-1.5 text-xs text-gray-500 hover:text-cyan-400 transition-colors mr-4"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span className="hidden sm:inline font-medium">All</span>
            </button>

            {/* Phase segments — all 7 */}
            <div className="flex items-center flex-1 overflow-x-auto min-w-0 gap-0">
              {phases.map((p, i) => {
                const isActive = p.id === selectedPhase;
                const isDone = assessmentData[p.id]?.completed;
                const PhaseIcon = p.icon;
                const phaseProgress = assessmentData[p.id]?.progress || 0;
                return (
                  <React.Fragment key={p.id}>
                    {i > 0 && (
                      <div className={`h-px w-4 flex-shrink-0 transition-colors ${
                        isDone ? 'bg-emerald-500/40' : 'bg-gray-800'
                      }`} />
                    )}
                    <button
                      type="button"
                      title={p.title}
                      onClick={() => handlePhaseSelect(p.id)}
                      className={`group flex-shrink-0 flex flex-col items-start px-2.5 py-1.5 rounded-xl transition-all duration-200 ${
                        isActive
                          ? 'bg-cyan-500/10 border border-cyan-500/25'
                          : isDone
                          ? 'hover:bg-emerald-500/5 border border-transparent'
                          : 'hover:bg-gray-900 border border-transparent'
                      }`}
                    >
                      {/* Icon + label row */}
                      <div className="flex items-center gap-1.5 mb-1.5">
                        {isDone ? (
                          <CheckCircle className="h-3 w-3 text-emerald-400 flex-shrink-0" />
                        ) : isActive ? (
                          <div className="h-3 w-3 rounded-full bg-cyan-500/30 border border-cyan-500 flex items-center justify-center flex-shrink-0">
                            <div className="h-1.5 w-1.5 rounded-full bg-cyan-400" />
                          </div>
                        ) : (
                          <div className="h-3 w-3 rounded-full border border-gray-700 flex-shrink-0" />
                        )}
                        <span className={`text-[11px] font-medium whitespace-nowrap transition-colors ${
                          isActive ? 'text-cyan-400' :
                          isDone ? 'text-emerald-400/70' :
                          'text-gray-600 group-hover:text-gray-400'
                        }`}>
                          {p.title}
                        </span>
                      </div>
                      {/* Fill bar */}
                      <div className="w-full h-0.5 bg-gray-800 rounded-full overflow-hidden">
                        <div
                          className={`h-full rounded-full transition-all duration-500 ${
                            isDone
                              ? 'bg-emerald-500/70'
                              : isActive
                              ? 'bg-gradient-to-r from-cyan-500 to-purple-500'
                              : 'bg-transparent'
                          }`}
                          style={{ width: isDone ? '100%' : isActive ? `${Math.max(phaseProgress, 4)}%` : '0%' }}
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
            Unknown segment "{params.slug}".{' '}
            <button className="underline" onClick={handleBackToPhases}>Return to all phases</button>
          </div>
        )}

        <div className="flex-1">
          <React.Suspense fallback={
            <div className="min-h-[60vh] bg-gray-950 flex items-center justify-center">
              <div className="animate-pulse text-sm text-gray-600">Loading assessment...</div>
            </div>
          }>
            <CurrentComponent />
          </React.Suspense>
        </div>
      </div>
    );
  } // end if (CurrentComponent || locked gate)

  // No phase selected — dark phase picker
  return (
    <div className="min-h-screen bg-black text-white">
      <div className="container mx-auto px-6 py-12">
        {unknownSlug && (
          <div className="mb-6 p-4 border border-red-500/30 bg-red-500/10 rounded-xl text-sm text-red-400">
            Unknown assessment segment "{params.slug}".{' '}
            <button className="underline" onClick={() => { setSelectedPhase(null); }}>
              Return to all phases
            </button>
          </div>
        )}

        {/* Header */}
        <div className="text-center mb-12">
          <div className="inline-block px-4 py-1 rounded-full bg-cyan-500/10 border border-cyan-500/30 mb-4">
            <span className="text-cyan-400 text-sm uppercase tracking-widest">7-Stage Framework</span>
          </div>
          <h1 className="text-4xl font-bold text-white mb-3">Choose Your Stage</h1>
          <p className="text-gray-500 text-lg max-w-xl mx-auto">
            Each stage builds on the previous. Work through them in order for the best results.
          </p>
        </div>

        {/* Overall progress bar */}
        <div className="max-w-xl mx-auto mb-10 flex items-center gap-4">
          <span className="text-sm text-gray-500 whitespace-nowrap">Overall Progress</span>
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
            const isCompleted = assessmentData[phase.id]?.completed || gateStatusVal === 'COMPLETED';
            const gateStatusVal = getStatus(phase.id);
            const isLocked = gateStatusVal === 'LOCKED';
            const phasePct = getProgress(phase.id);

            return (
              <button
                key={phase.id}
                type="button"
                onClick={() => handlePhaseSelect(phase.id)}
                disabled={false} // gate is shown as a screen, never silent-blocked
                className={`relative overflow-hidden group text-left rounded-2xl border p-6 transition-all duration-300 ${
                  isLocked
                    ? 'border-slate-800/60 bg-slate-900/40 cursor-pointer opacity-60'
                    : isCompleted
                    ? 'border-emerald-500/30 bg-gradient-to-br from-emerald-500/5 to-gray-900 hover:scale-[1.02]'
                    : 'border-gray-800 bg-gradient-to-br from-gray-900 to-black hover:border-cyan-500/40 hover:scale-[1.02]'
                }`}
              >
                {!isLocked && <div className={`absolute inset-0 bg-gradient-to-br ${phase.color} opacity-0 group-hover:opacity-5 transition-opacity rounded-2xl`} />}
                <div className="relative">
                  <div className="flex items-start justify-between mb-4">
                    <div className={`p-2.5 rounded-xl shadow-lg ${isLocked ? 'bg-slate-700' : `bg-gradient-to-br ${phase.color}`}`}>
                      {isLocked
                        ? <svg className="h-5 w-5 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z" /></svg>
                        : <Icon className="h-5 w-5 text-white" />
                      }
                    </div>
                    <div className="flex items-center gap-2">
                      {isCompleted && <CheckCircle className="h-4 w-4 text-emerald-400" />}
                      {isLocked && <span className="text-[10px] font-bold text-slate-500 bg-slate-800 px-1.5 py-0.5 rounded-full uppercase tracking-wide">Locked</span>}
                      <span className="text-xs text-gray-600 font-medium">Stage {index + 1}</span>
                    </div>
                  </div>
                  <h3 className={`font-semibold mb-1.5 text-sm ${isLocked ? 'text-slate-500' : 'text-white'}`}>{phase.title}</h3>
                  <p className={`text-xs leading-relaxed mb-4 ${isLocked ? 'text-slate-600' : 'text-gray-500'}`}>
                    {isLocked ? `Complete Stage ${index} to unlock this phase` : phase.description}
                  </p>
                  {/* Mini progress bar for in-progress phases */}
                  {!isLocked && phasePct > 0 && phasePct < 100 && (
                    <div className="w-full h-1 bg-gray-800 rounded-full overflow-hidden mb-3">
                      <div
                        className={`h-full rounded-full bg-gradient-to-r ${phase.color}`}
                        style={{ width: `${phasePct}%` }}
                      />
                    </div>
                  )}
                  <div className="flex items-center justify-between">
                    <span className={`text-xs ${isLocked ? 'text-slate-600' : 'text-gray-600'}`}>{phase.duration}</span>
                    <span className={`text-xs font-medium ${
                      isLocked ? 'text-slate-600' :
                      isCompleted ? 'text-emerald-400' :
                      'text-cyan-400 group-hover:text-cyan-300'
                    }`}>
                      {isLocked ? 'Locked' : isCompleted ? 'Completed ✓' : phasePct > 0 ? `${Math.round(phasePct)}% done` : 'Start →'}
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

// ── Simple page loading fallback ──────────────────────────────────────────────
function PageLoader() {
  return (
    <div className="min-h-screen bg-[#0a0a0f] flex items-center justify-center">
      <div className="animate-pulse text-sm text-slate-600">Loading...</div>
    </div>
  );
}

function App() {
  // Simple error boundary wrapper (hook-based fallback)
  const [routeError, setRouteError] = useState(null);
  const ErrorBoundary = ({ children }) => {
    if (routeError) {
      return (
        <div className="p-8 text-center">
          <h2 className="text-xl font-semibold mb-4">Something went wrong</h2>
          <p className="text-muted-foreground mb-4">{routeError.message}</p>
          <button
            className="px-4 py-2 rounded bg-primary text-primary-foreground"
            onClick={() => { setRouteError(null); window.location.hash = '#/assessment'; }}
          >
            Back to Assessments
          </button>
        </div>
      );
    }
    return children;
  };

  return (
    <AuthProvider>
      <AssessmentProvider>
        <NavigationProvider>
          <Router>
            <AppShell>
              <ErrorBoundary>
                <Routes>
                  <Route path="/" element={<LandingPage />} />
                  <Route path="/login" element={<LoginPage />} />
                  <Route path="/onboarding" element={<OnboardingPage />} />
                  <Route path="/assessment" element={<AssessmentPage />} />
                  <Route path="/assessment/:slug" element={<AssessmentPage />} />

                  {/* Main Dashboard */}
                  <Route path="/dashboard" element={<UnifiedDashboard />} />
                  <Route path="/dashboard/executive-summary" element={<Navigate to="/ai-insights" replace />} />

                  {/* AI / Insights */}
                  <Route path="/ai-insights" element={<AIInsightsPage />} />
                  <Route path="/ai-insights/recommendations" element={<AIInsightsPage />} />

                  {/* Ecosystem pages */}
                  <Route path="/venture-profile" element={
                    <React.Suspense fallback={<PageLoader />}><VentureProfilePage /></React.Suspense>
                  } />
                  <Route path="/actions" element={
                    <React.Suspense fallback={<PageLoader />}><ActionCenterPage /></React.Suspense>
                  } />
                  <Route path="/routing" element={
                    <React.Suspense fallback={<PageLoader />}><StrategyEnginePage /></React.Suspense>
                  } />

                  {/* Settings / profile */}
                  <Route path="/profile" element={<ProfileSettings />} />
                  <Route path="/profile/connections" element={
                    <React.Suspense fallback={<PageLoader />}><ConnectedAccountsPage /></React.Suspense>
                  } />
                  <Route path="/settings/account" element={
                    <React.Suspense fallback={<PageLoader />}><AccountSettingsPage /></React.Suspense>
                  } />
                  <Route path="/settings/consent" element={
                    <React.Suspense fallback={<PageLoader />}><ConsentSettingsPage /></React.Suspense>
                  } />

                  {/* Legacy redirect aliases */}
                  <Route path="/value-zone"        element={<React.Suspense fallback={null}><ValueZonePage /></React.Suspense>} />
                  <Route path="/mind-mapping"      element={<React.Suspense fallback={null}><MindMappingPage /></React.Suspense>} />
                  <Route path="/strategic-roadmap" element={<Navigate to="/assessment/market-research" replace />} />
                  <Route path="/ventures"          element={<Navigate to="/venture-profile" replace />} />
                  <Route path="/structure-entity"  element={<Navigate to="/assessment/business-pillars-planning" replace />} />
                  <Route path="/user-dashboard"    element={<Navigate to="/dashboard" replace />} />
                  <Route path="/ai-recommendations" element={<Navigate to="/ai-insights" replace />} />

                  {/* History */}
                  <Route path="/assessment-history" element={<AssessmentHistory />} />

                  {/* Catch-all → login or landing */}
                  <Route path="*" element={<Navigate to="/" replace />} />
                  </Routes>
                </ErrorBoundary>
            </AppShell>
          </Router>
        </NavigationProvider>
      </AssessmentProvider>
    </AuthProvider>
  );
}

export default App;
