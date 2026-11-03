/**
 * Route Prefetcher for Instant Real-Time UI Navigation
 * Preloads component chunks ahead of user actions (on hover/focus or during browser idle).
 */

const PREFETCH_MAP = {
  '/dashboard': () => import('../components/dashboard/UnifiedDashboard'),
  '/assessment': () => import('../components/assessment/Phase1Form'),
  '/venture-profile': () => import('../pages/VentureProfilePage.jsx'),
  '/action-center': () => import('../pages/ActionCenterPage.jsx'),
  '/ai-insights': () => import('../pages/AIInsightsPage.jsx'),
  '/strategy-engine': () => import('../pages/StrategyEnginePage.jsx'),
  '/venture-builder': () => import('../pages/VentureBuilderPage.jsx'),
  '/evidence-ledger': () => import('../pages/EvidenceLedgerPage.jsx'),
  '/assumption-tracker': () => import('../pages/AssumptionTrackerPage.jsx'),
  '/mind-mapping': () => import('../pages/MindMappingPage.jsx'),
  '/financial-records': () => import('../pages/FinancialRecordsPage.jsx'),
  '/account-settings': () => import('../pages/AccountSettingsPage.jsx'),
};

const prefetched = new Set();

/**
 * Prefetch a route component chunk immediately
 * @param {string} path - Target route path
 */
export function prefetchRoute(path) {
  if (!path || typeof path !== 'string') return;
  const basePath = path.split('?')[0].split('#')[0];
  const loader = PREFETCH_MAP[basePath];
  if (loader && !prefetched.has(basePath)) {
    prefetched.add(basePath);
    loader().catch(() => {
      prefetched.delete(basePath);
    });
  }
}

/**
 * Prefetches primary critical routes when the browser has idle CPU time
 */
export function prefetchCriticalRoutesOnIdle() {
  const critical = ['/dashboard', '/action-center', '/venture-builder', '/assessment'];
  const run = () => {
    critical.forEach(path => prefetchRoute(path));
  };

  if (typeof window !== 'undefined') {
    if ('requestIdleCallback' in window) {
      window.requestIdleCallback(run, { timeout: 2000 });
    } else {
      setTimeout(run, 1000);
    }
  }
}
