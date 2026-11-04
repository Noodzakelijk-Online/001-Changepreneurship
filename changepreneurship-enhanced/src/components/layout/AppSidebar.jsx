/**
 * AppSidebar — Sprint 8
 *
 * Left navigation sidebar for authenticated users.
 * Mirrors the Manus reference UI and CEO document Section 3.3.
 *
 * Structure:
 *   [Logo / Brand]
 *   ─── OVERVIEW ────────────────
 *   Journey Map
 *   ─── PHASE 1: SELF-DISCOVERY ─
 *   🧭 Entrepreneur Discovery  [status badge]
 *   💰 Value Zone
 *   🧠 Mind Map
 *   ─── PHASE 2: IDEA DISCOVERY ─
 *   💡 Idea Discovery          [LOCKED]
 *   ⚡ Strategy Engine
 *   ... (phases 3-7)
 *   ─────────────────────────────
 *   ⚙️ Settings
 *   🚪 Sign Out
 *
 * Phase gating: locked phases show a lock icon and grey text.
 * Progress %: shown next to each phase header.
 * Active item: highlighted with accent colour.
 */
import { useState, useEffect } from 'react';
import { Link, useLocation, useNavigate } from 'react-router';
import {
  Map, Lightbulb, Search, Building2, FlaskConical,
  Rocket, Settings, LogOut, ChevronDown,
  ChevronRight, Lock, CheckCircle2, Compass, Zap,
  Brain, Target, BarChart3, X, Link2, KeyRound,
  Activity, ClipboardList,
} from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';
import { useVentureState } from '../../contexts/VentureStateContext';
import apiService from '../../services/api.js';
import { prefetchRoute } from '../../lib/routePrefetch.js';

// ─── Phase / nav structure ───────────────────────────────────────────────────
// Matches CEO doc Section 3.3 + Manus reference UI
const NAV_STRUCTURE = [
  {
    type: 'section',
    label: 'OVERVIEW',
    items: [
      { label: 'Journey Map',     icon: Map,           path: '/dashboard',       id: 'journey-map' },
      { label: 'Venture Profile', icon: Target,         path: '/venture-profile', id: 'venture-profile' },
      { label: 'Action Center',   icon: ClipboardList,  path: '/action-center',   id: 'actions' },
      { label: 'AI Insights',     icon: Brain,          path: '/ai-insights',     id: 'ai-insights' },
    ],
  },
  {
    type: 'phase',
    phaseKey: 'phase1',
    phaseNumber: 1,
    label: 'PHASE 1: SELF-DISCOVERY',
    items: [
      { label: 'Entrepreneur Discovery', icon: Compass, path: '/assessment/self-discovery-assessment', id: 'self-discovery' },
    ],
  },
  {
    type: 'phase',
    phaseKey: 'phase2',
    phaseNumber: 2,
    label: 'PHASE 2: IDEA DISCOVERY',
    items: [
      { label: 'Idea Discovery',  icon: Lightbulb, path: '/assessment/idea-discovery', id: 'idea-discovery' },
      { label: 'Strategy Engine', icon: Zap,       path: '/strategy-engine',           id: 'strategy' },
    ],
  },
  {
    type: 'phase',
    phaseKey: 'phase3',
    phaseNumber: 3,
    label: 'PHASE 3: MARKET RESEARCH',
    items: [
      { label: 'Market Discovery',  icon: Search,    path: '/assessment/market-research', id: 'market-research' },
    ],
  },
  {
    type: 'phase',
    phaseKey: 'phase4',
    phaseNumber: 4,
    label: 'PHASE 4: BUSINESS PILLARS',
    items: [
      { label: 'Execution Lab',      icon: Building2,  path: '/assessment/business-pillars-planning', id: 'business-pillars' },
    ],
  },
  {
    type: 'phase',
    phaseKey: 'phase5',
    phaseNumber: 5,
    label: 'PHASE 5: CONCEPT TESTING',
    items: [
      { label: 'Concept Testing', icon: FlaskConical, path: '/assessment/product-concept-testing', id: 'concept-testing' },
    ],
  },
  {
    type: 'phase',
    phaseKey: 'phase6',
    phaseNumber: 6,
    label: 'PHASE 6: BUSINESS DEVELOPMENT',
    items: [
      { label: 'Business Development', icon: BarChart3, path: '/assessment/business-development', id: 'business-development' },
    ],
  },
  {
    type: 'phase',
    phaseKey: 'phase7',
    phaseNumber: 7,
    label: 'PHASE 7: PROTOTYPE TESTING',
    items: [
      { label: 'Prototype Testing', icon: Rocket, path: '/assessment/business-prototype-testing', id: 'prototype-testing' },
    ],
  },
];

// ─── Helper: is a phase locked? ──────────────────────────────────────────────
// T1-fix: ONLY VALIDATED_COMPLETE counts as done for sequential unlock.
// DRAFT_COMPLETE is a separate amber state — form done but evidence pending.
// The backend's `locked` field (via phaseGates) is the authoritative source;
// this helper is a fast UI pre-check using the phase-order status map.
const DONE_STATUSES = new Set(['VALIDATED_COMPLETE']);

function isPhaseAccessible(phaseNumber, gateStatus) {
  if (phaseNumber <= 1) return true;
  const prevGate = gateStatus[String(phaseNumber - 1)];
  return DONE_STATUSES.has(prevGate);
}

function phaseGateHint(phaseNumber, gateStatus) {
  if (phaseNumber <= 1) return null;
  const prevStatus = gateStatus[String(phaseNumber - 1)];
  if (prevStatus === 'IN_PROGRESS') return `Phase ${phaseNumber - 1} in progress — finish it first`;
  if (prevStatus === 'DRAFT_COMPLETE') return `Phase ${phaseNumber - 1} needs validation evidence`;
  if (!prevStatus || prevStatus === 'NOT_STARTED') return `Complete Phase ${phaseNumber - 1} first`;
  return null;
}

// ─── PhaseProgress bar ───────────────────────────────────────────────────────
function MiniProgress({ pct }) {
  if (pct == null) return null;
  return (
    <div className="mt-0.5 w-full bg-card rounded-full h-1">
      <div
        className="h-1 rounded-full bg-primary transition-all"
        style={{ width: `${Math.min(100, pct)}%` }}
      />
    </div>
  );
}

// ─── Sidebar content ─────────────────────────────────────────────────────────
export default function AppSidebar({ onClose }) {
  const location = useLocation();
  const navigate = useNavigate();
  const { logout } = useAuth();
  const { phaseGates, gatesLoading, founderMatrix } = useVentureState();

  // Build numeric-keyed gate/progress maps from VentureStateContext
  const gateStatus = Object.fromEntries(
    Object.values(phaseGates).map(g => [String(g.order), g.status])
  );
  const phaseProgress = Object.fromEntries(
    Object.values(phaseGates).map(g => [String(g.order), g.progress_percentage ?? 0])
  );

  const [collapsed, setCollapsed]         = useState({});   // which phase sections are collapsed
  const [venture, setVenture]             = useState(null); // active venture for context strip
  const [pendingCount, setPendingCount]   = useState(0);    // action badge

  // Load venture context + actions from backend (no longer fetches phase gates or founder matrix).
  // Founder matrix must come from VentureStateContext only.
  useEffect(() => {
    async function load() {
      try {
        const [activeRes, actionsRes] = await Promise.allSettled([
          apiService.request('/v1/ventures/active'),
          apiService.request('/v1/actions/pending'),
        ]);

        // Pending actions badge
        if (actionsRes.status === 'fulfilled' && actionsRes.value.success) {
          setPendingCount(actionsRes.value.data?.count || 0);
        }

        if (activeRes.status === 'fulfilled' && activeRes.value.success) {
          setVenture(activeRes.value.data?.venture || null);
        }
      } catch {
        // On network/auth error: leave state unchanged
      }
    }
    load();
  }, [location.pathname]);

  async function handleSignOut() {
    const result = await logout();
    if (result?.stale) return;
    navigate('/');
  }

  function toggleCollapse(key) {
    setCollapsed(prev => ({ ...prev, [key]: !prev[key] }));
  }

  const isActive = (path) => location.pathname === path || location.pathname.startsWith(path + '/');

  const route = (founderMatrix?.recommended_route || '').toUpperCase()
  const ROUTE_BADGE = {
    CONTINUE: 'bg-emerald-500/10 border-emerald-500/20 text-emerald-700',
    PAUSE:    'bg-yellow-500/10 border-yellow-500/20 text-amber-800',
    STOP:     'bg-red-500/10 border-red-500/20 text-red-700',
    PIVOT:    'bg-primary/10 border-primary/20 text-primary',
  }

  return (
    <aside className="flex flex-col h-full bg-background border-r border-border text-foreground w-60 shrink-0 select-none">
      {/* Brand */}
      <div className="flex items-center justify-between px-4 py-4 border-b border-border">
        <Link to="/dashboard" className="flex items-center gap-2" onClick={onClose}>
          <div className="w-7 h-7 rounded-lg bg-primary   flex items-center justify-center text-foreground font-bold text-sm">C</div>
          <span className="font-semibold text-sm tracking-tight">Changepreneurship</span>
        </Link>
        {onClose && (
          <button onClick={onClose} className="lg:hidden text-muted-foreground hover:text-foreground">
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      {/* Venture context strip */}
      {venture && (
        <Link
          to="/venture-profile"
          onClick={onClose}
          onMouseEnter={() => prefetchRoute('/venture-profile')}
          onFocus={() => prefetchRoute('/venture-profile')}
          className="flex flex-col gap-1 px-4 py-3 border-b border-border hover:bg-muted transition-colors group"
        >
          <div className="flex items-center gap-1.5">
            <Activity className="h-3 w-3 text-muted-foreground shrink-0" />
            <span className="text-xs font-bold text-muted-foreground uppercase tracking-widest">Active Venture</span>
            {route && (
              <span className={`ml-auto text-xs font-bold px-1.5 py-0.5 rounded-full border shrink-0 ${ROUTE_BADGE[route] || 'bg-muted border-border text-muted-foreground'}`}>
                {route}
              </span>
            )}
          </div>
          <p className="text-xs text-muted-foreground leading-snug group-hover:text-foreground transition-colors truncate">
            {(venture.idea_clarified || venture.idea_raw || 'Untitled venture').slice(0, 50)}
          </p>
          {venture.status && (
            <span className="text-xs text-muted-foreground">{venture.status}</span>
          )}
        </Link>
      )}

      {/* Scrollable nav */}
      <nav className="flex-1 overflow-y-auto py-2 scrollbar-thin scrollbar-thumb-slate-700">
        {NAV_STRUCTURE.map((section) => {
          if (section.type === 'section') {
            return (
              <div key={section.label} className="mb-1">
                <div className="px-4 py-1.5">
                  <span className="text-xs font-semibold text-muted-foreground tracking-widest uppercase">
                    {section.label}
                  </span>
                </div>
                {section.items.map(item => (
                  <NavItem
                    key={item.id}
                    item={item}
                    active={isActive(item.path)}
                    onClick={onClose}
                    badge={item.id === 'actions' && pendingCount > 0 ? pendingCount : undefined}
                  />
                ))}
              </div>
            );
          }

          // Phase section
          const phaseNum  = section.phaseNumber;
          const accessible = gatesLoading ? true : isPhaseAccessible(phaseNum, gateStatus);
          const status    = gatesLoading ? undefined : gateStatus[String(phaseNum)];
          const pct       = phaseProgress[String(phaseNum)] ?? 0;
          const isOpen    = collapsed[section.phaseKey] !== true; // default open

          return (
            <div key={section.phaseKey} className="mb-1">
              {/* Phase header — clickable to collapse */}
              <button
                onClick={() => toggleCollapse(section.phaseKey)}
                className="w-full flex items-center gap-2 px-4 py-1.5 group"
              >
                <span className={`text-xs font-semibold tracking-widest uppercase flex-1 text-left ${accessible ? 'text-muted-foreground' : 'text-muted-foreground'}`}>
                  {section.label}
                </span>
                {phaseNum === 1 && Object.keys(gateStatus).length === 0 && (
                  <span className="text-xs font-bold text-primary bg-primary/15 px-1.5 py-0.5 rounded-full mr-1 shrink-0">START</span>
                )}
                <PhaseStatusBadge status={status} accessible={accessible} pct={pct} />
                {isOpen
                  ? <ChevronDown className="h-3 w-3 text-muted-foreground shrink-0" />
                  : <ChevronRight className="h-3 w-3 text-muted-foreground shrink-0" />
                }
              </button>

              {/* Progress bar under phase header */}
              {accessible && pct > 0 && (
                <div className="px-4 mb-1">
                  <MiniProgress pct={pct} />
                </div>
              )}

              {/* Locked gate hint */}
              {isOpen && !accessible && (
                <p className="px-6 py-1 text-xs text-muted-foreground italic">
                  {phaseGateHint(phaseNum, gateStatus) || `Locked`}
                </p>
              )}

              {/* Phase items */}
              {isOpen && section.items.map((item, idx) => {
                const itemAccessible = accessible || (idx === 0 && phaseNum === 1);
                return (
                  <NavItem
                    key={item.id}
                    item={item}
                    active={isActive(item.path)}
                    locked={!itemAccessible}
                    onClick={onClose}
                    indent
                  />
                );
              })}
            </div>
          );
        })}
      </nav>

      {/* Bottom actions */}
      <div className="border-t border-border py-2">
        <NavItem
          item={{ label: 'Profile & Privacy', icon: Settings, path: '/profile' }}
          active={isActive('/profile')}
          onClick={onClose}
        />
        <NavItem
          item={{ label: 'Connected Accounts', icon: Link2, path: '/connected-accounts' }}
          active={isActive('/connected-accounts')}
          onClick={onClose}
        />
        <NavItem
          item={{ label: 'Account Settings', icon: KeyRound, path: '/account-settings' }}
          active={isActive('/account-settings')}
          onClick={onClose}
        />
        <button
          onClick={handleSignOut}
          className="w-full flex items-center gap-3 px-4 py-2 text-sm text-red-700 hover:bg-red-500/10 hover:text-red-700 transition-colors"
        >
          <LogOut className="h-4 w-4 shrink-0" />
          <span>Sign Out</span>
        </button>
      </div>
    </aside>
  );
}

// ─── NavItem ──────────────────────────────────────────────────────────────────
function NavItem({ item, active, locked, onClick, indent, badge }) {
  const { icon: Icon, label, path } = item;

  const base = 'w-full flex items-center gap-3 py-2 text-sm transition-colors rounded-sm';
  const px   = indent ? 'px-6' : 'px-4';

  if (locked) {
    return (
      <div className={`${base} ${px} text-muted-foreground cursor-not-allowed`}>
        <Lock className="h-4 w-4 shrink-0" />
        <span>{label}</span>
      </div>
    );
  }

  return (
    <Link
      to={path}
      onClick={onClick}
      onMouseEnter={() => prefetchRoute(path)}
      onFocus={() => prefetchRoute(path)}
      className={`${base} ${px} ${
        active
          ? 'bg-primary/20 text-primary border-r-2 border-primary'
          : 'text-muted-foreground hover:bg-muted hover:text-foreground'
      }`}
    >
      <Icon className="h-4 w-4 shrink-0" />
      <span className="truncate flex-1">{label}</span>
      {badge > 0 && (
        <span className="ml-auto flex items-center justify-center min-w-[18px] h-[18px] px-1 rounded-full bg-success text-foreground text-xs font-bold shrink-0">
          {badge > 99 ? '99+' : badge}
        </span>
      )}
    </Link>
  );
}

// ─── Phase status badge ───────────────────────────────────────────────────────
function PhaseStatusBadge({ status, accessible, pct }) {
  if (!accessible) {
    return <Lock className="h-3 w-3 text-muted-foreground shrink-0" />;
  }
  // T1-fix: canonical status — VALIDATED_COMPLETE = green, DRAFT_COMPLETE = amber
  if (status === 'VALIDATED_COMPLETE') {
    return <CheckCircle2 className="h-3 w-3 text-emerald-700 shrink-0" />;
  }
  if (status === 'DRAFT_COMPLETE') {
    // Form done but missing evidence — amber partial-check, NOT green done
    return <CheckCircle2 className="h-3 w-3 text-amber-800 shrink-0" />;
  }
  if (status === 'IN_PROGRESS' && pct > 0) {
    return <span className="text-xs text-primary font-medium shrink-0">{Math.round(pct)}%</span>;
  }
  return null;
}
