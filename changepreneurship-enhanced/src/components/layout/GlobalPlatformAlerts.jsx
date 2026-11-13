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

  // 2. Actual phase blockers. Ordinary future prerequisite locks are already
  // visible on the roadmap; they must not look like a crisis on first arrival.
  phases.forEach(p => {
    const predecessor = phases.find(previous => previous.order === p.order - 1);
    const ordinaryFutureLock = p.assessment_id == null && predecessor
      && predecessor.status !== 'VALIDATED_COMPLETE'
      && p.lock_reason === `Complete ${predecessor.name} first`;
    if (ordinaryFutureLock) return;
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
  const { isAuthenticated, user } = useAuth();
  const { phaseGates, ventureState } = useVentureState();

  const [alerts, setAlerts]       = useState([]);
  const [dismissed, setDismissed] = useState(new Set());
  const [resendState, setResendState] = useState('idle');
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

  const showEmailVerificationBanner = Boolean(user && user.email_verified === false);
  const handleResendVerification = async () => {
    if (resendState === 'sending') return;
    setResendState('sending');
    const res = await apiService.post('/auth/resend-verification', {});
    setResendState(res?.success ? 'sent' : 'error');
  };

  // Filter out dismissed alerts (non-blocker only)
  const visible = alerts.filter(a => !a.dismissKey || !dismissed.has(a.dismissKey));
  if (visible.length === 0 && !showEmailVerificationBanner) return null;

  const top = visible[0];

  const STYLES = {
    blocker: {
      bar:    'bg-red-50 border-b border-red-500/30',
      icon:   <AlertTriangle aria-hidden="true" className="h-4 w-4 text-red-700 shrink-0" />,
      text:   'text-red-700',
      btn:    'text-red-700 hover:text-red-700 border-red-500/30 hover:border-red-400/50',
    },
    stale: {
      bar:    'bg-card border-b border-border',
      icon:   <Clock aria-hidden="true" className="h-4 w-4 text-muted-foreground shrink-0" />,
      text:   'text-foreground',
      btn:    'text-muted-foreground hover:text-foreground border-border hover:border-border',
    },
    pending: {
      bar:    'bg-accent border-b border-primary/20',
      icon:   <ClipboardList aria-hidden="true" className="h-4 w-4 text-primary shrink-0" />,
      text:   'text-primary',
      btn:    'text-primary hover:text-primary border-primary/30 hover:border-primary/50',
    },
    contradiction: {
      bar:    'bg-yellow-50 border-b border-yellow-500/20',
      icon:   <Zap aria-hidden="true" className="h-4 w-4 text-amber-800 shrink-0" />,
      text:   'text-amber-800',
      btn:    'text-amber-800 hover:text-amber-800 border-yellow-500/30 hover:border-yellow-400/50',
    },
  };

  const s = top ? (STYLES[top.type] || STYLES.stale) : STYLES.stale;

  return (
    <>
      {showEmailVerificationBanner && (
        <div className="w-full px-4 py-2.5 flex flex-wrap items-center gap-3 bg-amber-50 border-b border-amber-500/30 z-40">
          <AlertTriangle aria-hidden="true" className="h-4 w-4 text-amber-800 shrink-0" />
          <p role="status" className="flex-1 min-w-48 text-sm leading-snug text-amber-900">
            Verify your email address to unlock your 15 starter Venture Credits and protect account recovery.
          </p>
          <div className="flex items-center gap-2 shrink-0">
            {resendState === 'sent' ? (
              <span className="text-xs font-semibold text-emerald-700">Verification email sent — check your inbox</span>
            ) : (
              <button
                type="button"
                onClick={handleResendVerification}
                disabled={resendState === 'sending'}
                className="text-xs font-medium text-amber-900 border border-amber-600/30 rounded-md px-2.5 py-1 hover:bg-amber-100 disabled:opacity-50"
              >
                {resendState === 'sending' ? 'Sending…' : 'Resend verification email'}
              </button>
            )}
            {resendState === 'error' && (
              <span className="text-xs text-red-700">Could not resend right now</span>
            )}
          </div>
        </div>
      )}
      {top && (
        <div className={`w-full px-4 py-2.5 flex flex-wrap items-center gap-3 ${s.bar} z-40`}>
          {s.icon}
          <p
            role={top.type === 'blocker' ? 'alert' : 'status'}
            className={`flex-1 min-w-48 text-sm leading-snug ${s.text}`}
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
                className="text-muted-foreground hover:text-muted-foreground transition-colors"
                aria-label="Dismiss"
              >
                <X aria-hidden="true" className="h-3.5 w-3.5" />
              </button>
            )}
            {visible.length > 1 && (
              <span className="text-xs text-muted-foreground">+{visible.length - 1} more</span>
            )}
          </div>
        </div>
      )}
    </>
  );
}
