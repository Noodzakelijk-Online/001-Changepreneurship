/**
 * GlobalPlatformAlerts — persistent alert bar shown on every authenticated page.
 *
 * CEO doc Section 2.5 failure #2: "The platform fails if it allows a user to
 * proceed normally while a serious blocker is present."
 *
 * Fetches live status every 15 minutes and shows:
 *  - HARD_STOP blockers (red, dismissable only by resolving)
 *  - Contradiction alerts (yellow)
 *  - Stale data warnings (slate)
 *  - Pending action count (indigo)
 *
 * One alert shown at a time (highest priority). User can dismiss non-critical.
 */
import { useState, useEffect, useCallback, useRef } from 'react';
import { useLocation, useNavigate } from 'react-router';
import { AlertTriangle, X, ChevronRight, Clock, ClipboardList, Zap } from 'lucide-react';
import apiService from '../../services/api.js';
import { useAuth } from '../../contexts/AuthContext.jsx';
import { useVentureState } from '../../contexts/VentureStateContext.jsx';

// Pages that suppress the alert bar (onboarding / public)
const SUPPRESS_PATHS = ['/', '/login', '/onboarding'];

// How often to refresh (ms)
const POLL_INTERVAL = 15 * 60 * 1000; // 15 minutes

// ─── Alert priority order: higher index = lower priority ─────────────────────
function buildAlerts(phases, blockers, pendingCount, stalePhases) {
  const alerts = [];

  // 1. Canonical active HARD_STOP / HARD_BLOCK records
  blockers.forEach((blocker, index) => {
    const level = Number(blocker.level) || 0;
    const severity = blocker.severity || blocker.block_level || blocker.type;
    if (!['HARD_STOP', 'HARD_BLOCK'].includes(severity) && level < 4) return;

    const isHardStop = severity === 'HARD_STOP' || level >= 5;
    alerts.push({
      id: `blocker_${blocker.id ?? index}`,
      type: 'blocker',
      priority: isHardStop ? 12 : 11,
      message: blocker.unlock_condition
        || blocker.message
        || 'A critical blocker requires your attention.',
      action: 'Review blockers',
      path: '/dashboard',
      dismissKey: null,
    });
  });

  // 2. Canonical phase-gate BLOCKED states
  phases.forEach(p => {
    if (p.status === 'BLOCKED') {
      alerts.push({
        id: `phase_blocker_${p.id}`,
        type: 'blocker',
        priority: 10,
        message: `Phase ${p.order} is blocked — ${p.lock_reason || 'a critical requirement was not yet met.'}`,
        action: 'Review blockers',
        path: '/dashboard',
        dismissKey: null, // cannot dismiss blockers
      });
    }
  });

  // 3. Stale data warnings
  stalePhases.forEach(p => {
    alerts.push({
      id: `stale_${p.id}`,
      type: 'stale',
      priority: 5,
      message: `Your ${p.name} data is stale — revisit to keep your venture analysis current.`,
      action: 'Review',
      path: `/assessment/${p.slug}`,
      dismissKey: `stale_dismissed_${p.id}`,
    });
  });

  // 4. Pending actions
  if (pendingCount > 0) {
    alerts.push({
      id: 'pending_actions',
      type: 'pending',
      priority: 3,
      message: `You have ${pendingCount} pending platform action${pendingCount > 1 ? 's' : ''} waiting for your review.`,
      action: 'View actions',
      path: '/action-center',
      dismissKey: `pending_dismissed_${pendingCount}`,
    });
  }

  // Sort by priority descending
  alerts.sort((a, b) => b.priority - a.priority);
  return alerts;
}

const PHASE_SLUGS = {
  self_discovery: 'self-discovery-assessment',
  idea_discovery: 'idea-discovery',
  market_research: 'market-research',
  business_pillars: 'business-pillars-planning',
  product_concept_testing: 'product-concept-testing',
  business_development: 'business-development',
  business_prototype_testing: 'business-prototype-testing',
};

export default function GlobalPlatformAlerts() {
  const location = useLocation();
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();
  const { phaseGates, ventureState } = useVentureState();

  const [alerts, setAlerts]       = useState([]);
  const [dismissed, setDismissed] = useState(new Set());
  const pollRef = useRef(null);

  const suppress = SUPPRESS_PATHS.includes(location.pathname) || !isAuthenticated;

  const fetchAlerts = useCallback(async () => {
    if (!isAuthenticated) return;
    try {
      const [actionsRes] = await Promise.allSettled([
        apiService.request('/v1/actions/pending'),
      ]);

      // Use phaseGates from VentureStateContext (single source of truth)
      const phases = Object.entries(phaseGates).map(([id, gate]) => ({ ...gate, id }));
      const blockers = Array.isArray(ventureState?.blockers) ? ventureState.blockers : [];
      let pendingCount = 0;

      if (actionsRes.status === 'fulfilled' && actionsRes.value.success) {
        pendingCount = actionsRes.value.data?.count || 0;
      }

      const stalePhases = phases
        .filter(p => p.status === 'STALE')
        .slice(0, 1) // max 1 stale alert
        .map(p => ({ ...p, slug: PHASE_SLUGS[p.id] || '' }));

      setAlerts(buildAlerts(phases, blockers, pendingCount, stalePhases));
    } catch (_) {
      // Silently fail — alerts are non-critical
    }
  }, [isAuthenticated, phaseGates, ventureState]);

  useEffect(() => {
    if (suppress) return;
    fetchAlerts();
    pollRef.current = setInterval(fetchAlerts, POLL_INTERVAL);
    return () => clearInterval(pollRef.current);
  }, [suppress, fetchAlerts, location.pathname]);

  if (suppress) return null;

  // Filter out dismissed alerts (non-blocker only)
  const visible = alerts.filter(a => !a.dismissKey || !dismissed.has(a.dismissKey));
  if (visible.length === 0) return null;

  const top = visible[0];

  const STYLES = {
    blocker: {
      bar:    'bg-red-950/90 border-b border-red-500/30',
      icon:   <AlertTriangle aria-hidden="true" className="h-4 w-4 text-red-400 shrink-0" />,
      text:   'text-red-200',
      btn:    'text-red-300 hover:text-red-100 border-red-500/30 hover:border-red-400/50',
    },
    stale: {
      bar:    'bg-slate-900/95 border-b border-slate-700/50',
      icon:   <Clock aria-hidden="true" className="h-4 w-4 text-slate-400 shrink-0" />,
      text:   'text-slate-300',
      btn:    'text-slate-400 hover:text-slate-200 border-slate-600/50 hover:border-slate-500',
    },
    pending: {
      bar:    'bg-indigo-950/80 border-b border-indigo-500/20',
      icon:   <ClipboardList aria-hidden="true" className="h-4 w-4 text-indigo-400 shrink-0" />,
      text:   'text-indigo-200',
      btn:    'text-indigo-300 hover:text-indigo-100 border-indigo-500/30 hover:border-indigo-400/50',
    },
    contradiction: {
      bar:    'bg-yellow-950/80 border-b border-yellow-500/20',
      icon:   <Zap aria-hidden="true" className="h-4 w-4 text-yellow-400 shrink-0" />,
      text:   'text-yellow-200',
      btn:    'text-yellow-300 hover:text-yellow-100 border-yellow-500/30 hover:border-yellow-400/50',
    },
  };

  const s = STYLES[top.type] || STYLES.stale;

  return (
    <div className={`w-full pl-14 pr-4 py-2.5 md:px-4 flex items-center gap-3 ${s.bar} backdrop-blur-sm z-40`}>
      {s.icon}
      <p
        role={top.type === 'blocker' ? 'alert' : 'status'}
        className={`flex-1 text-xs leading-snug ${s.text}`}
      >
        {top.message}
      </p>
      <div className="flex items-center gap-2 shrink-0">
        {top.path && (
          <button
            onClick={() => navigate(top.path)}
            className={`flex items-center gap-1 text-xs border rounded-md px-2 py-1 transition-colors ${s.btn}`}
          >
            {top.action}
            <ChevronRight aria-hidden="true" className="h-3 w-3" />
          </button>
        )}
        {top.dismissKey && (
          <button
            onClick={() => setDismissed(prev => new Set([...prev, top.dismissKey]))}
            className="text-slate-600 hover:text-slate-400 transition-colors"
            aria-label="Dismiss"
          >
            <X aria-hidden="true" className="h-3.5 w-3.5" />
          </button>
        )}
        {visible.length > 1 && (
          <span className="text-[10px] text-slate-600">+{visible.length - 1} more</span>
        )}
      </div>
    </div>
  );
}
