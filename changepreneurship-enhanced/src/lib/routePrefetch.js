/**
 * Route Prefetcher for Instant Real-Time UI Navigation
 * Preloads component chunks and warms SWR API caches ahead of user actions
 * (on hover/focus or during browser idle).
 */
import apiService from '../services/api.js';

const PREFETCH_MAP = {
  '/venture-map': () => import('../pages/VentureMatrixPage.jsx'),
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

const ROUTE_DATA_PREFETCH = {
  '/dashboard': ['/v1/user/runway', '/v1/actions/pending', '/v1/vos/assumptions'],
  '/action-center': ['/v1/actions/pending'],
  '/venture-builder': ['/v1/venture-builder/components'],
  '/venture-profile': ['/v1/ventures/profile', '/v1/ventures/active'],
  '/evidence-ledger': ['/v1/evidence?sort=newest&page=1&per_page=25', '/v1/evidence'],
  '/assumption-tracker': ['/v1/vos/assumptions?page=1&per_page=20&sort=newest', '/v1/vos/assumptions'],
  '/strategy-engine': ['/v1/venture/strategy'],
  '/mind-mapping': ['/v1/mind-map'],
};

const prefetched = new Set();

/**
 * Prefetch a route component chunk and warm its data cache immediately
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
  const apiEndpoints = ROUTE_DATA_PREFETCH[basePath];
  if (apiEndpoints) {
    for (const endpoint of apiEndpoints) {
      apiService.preload(endpoint);
    }
  }
}

/**
 * Prefetches primary critical routes when the browser has idle CPU time
 */
export function prefetchCriticalRoutesOnIdle() {
  const critical = [
    '/dashboard',
    '/action-center',
    '/venture-builder',
    '/assessment',
    '/venture-profile',
    '/evidence-ledger',
    '/assumption-tracker',
    '/strategy-engine',
    '/mind-mapping',
  ];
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
