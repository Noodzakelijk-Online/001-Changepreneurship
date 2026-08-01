import React from 'react';
import { CheckCircle, ArrowRight, Sparkles, Loader2, Route, AlertTriangle, Zap } from 'lucide-react';
import { useAssessment } from '../../contexts/AssessmentContext';
import { scoreColorClass } from '@/lib/utils.js';

// Human-readable phase names
const PHASE_NAMES = {
  self_discovery: 'Self Discovery',
  idea_discovery: 'Idea Discovery',
  market_research: 'Market Research',
  business_pillars: 'Business Pillars',
  product_concept_testing: 'Product Concept Testing',
  business_development: 'Business Development',
  business_prototype_testing: 'Business Prototype Testing',
};

function scoreBg(score) {
  if (score >= 70) return 'bg-emerald-500/15 border-emerald-500/30';
  if (score >= 50) return 'bg-yellow-500/15 border-yellow-500/30';
  return 'bg-orange-500/15 border-orange-500/30';
}

// Map routing category to a user-readable label + colour
const ROUTING_CATEGORY_LABELS = {
  ACCELERATE:              { label: 'Accelerate',          color: 'emerald' },
  CONTINUE:                { label: 'Continue',            color: 'sky' },
  LOW_CAPITAL:             { label: 'Low-capital path',    color: 'sky' },
  DEEP_TECH:               { label: 'Deep-tech path',      color: 'purple' },
  OPERATIONS_CLEANUP:      { label: 'Operations cleanup',  color: 'yellow' },
  CORPORATE_TRANSITION:    { label: 'Corporate transition', color: 'yellow' },
  IMPACT_SOCIAL:           { label: 'Social impact path',  color: 'teal' },
  DEBT_CONSCIOUS:          { label: 'Debt-conscious path', color: 'orange' },
  STABILIZE:               { label: 'Stabilise first',     color: 'orange' },
  HARD_STOP:               { label: 'Hard Stop',           color: 'red' },
};

function RoutingBadge({ category }) {
  if (!category) return null;
  const info = ROUTING_CATEGORY_LABELS[category] || { label: category, color: 'slate' };
  const COLOR_MAP = {
    emerald: 'bg-emerald-500/10 border-emerald-500/20 text-emerald-400',
    sky:     'bg-sky-500/10 border-sky-500/20 text-sky-400',
    purple:  'bg-purple-500/10 border-purple-500/20 text-purple-400',
    teal:    'bg-teal-500/10 border-teal-500/20 text-teal-400',
    yellow:  'bg-yellow-500/10 border-yellow-500/20 text-yellow-400',
    orange:  'bg-orange-500/10 border-orange-500/20 text-orange-400',
    red:     'bg-red-500/10 border-red-500/20 text-red-400',
    slate:   'bg-slate-500/10 border-slate-500/20 text-slate-400',
  };
  return (
    <span className={`inline-flex items-center gap-1.5 text-[11px] font-bold px-2.5 py-1 rounded-full border ${COLOR_MAP[info.color]}`}>
      <Route className="h-3 w-3" />
      {info.label}
    </span>
  );
}

function RoutingPanel({ routing }) {
  if (!routing) return null;
  const { category, next_action, reroute_message, blocked_actions = [] } = routing;
  const hasReroute = reroute_message?.detected;
  const hasBlocked = blocked_actions.length > 0;

  return (
    <div className="mt-4 rounded-xl border border-white/8 bg-white/[0.02] overflow-hidden">
      {/* Header */}
      <div className="flex items-center gap-2 px-4 py-2.5 border-b border-white/5">
        <Zap className="h-3.5 w-3.5 text-indigo-400" />
        <span className="text-xs font-semibold text-indigo-300 uppercase tracking-wider">Platform Routing</span>
        <RoutingBadge category={category} />
      </div>

      <div className="px-4 py-3 space-y-3">
        {/* Reroute warning */}
        {hasReroute && (
          <div className="flex items-start gap-2 p-2.5 rounded-lg bg-orange-500/8 border border-orange-500/20">
            <AlertTriangle className="h-3.5 w-3.5 text-orange-400 mt-0.5 shrink-0" />
            <div>
              <p className="text-xs font-semibold text-orange-300">Reroute Detected</p>
              <p className="text-xs text-orange-200/70 leading-relaxed mt-0.5">{reroute_message.why}</p>
              {reroute_message.unlock_condition && (
                <p className="text-xs text-slate-500 mt-1">Unlock: {reroute_message.unlock_condition}</p>
              )}
            </div>
          </div>
        )}

        {/* Next action */}
        {next_action && (
          <div>
            <p className="text-[10px] font-semibold text-slate-500 uppercase tracking-widest mb-1">Next Action</p>
            <p className="text-xs text-slate-300 leading-relaxed">{next_action.description}</p>
            {next_action.success_criteria && (
              <p className="text-xs text-slate-600 mt-1 italic">{next_action.success_criteria}</p>
            )}
          </div>
        )}

        {/* Blocked actions */}
        {hasBlocked && (
          <div>
            <p className="text-[10px] font-semibold text-red-500/60 uppercase tracking-widest mb-1">Blocked Actions</p>
            <ul className="space-y-1">
              {blocked_actions.slice(0, 3).map((b, i) => (
                <li key={i} className="text-xs text-red-400/70 flex items-center gap-1.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-red-500/40 shrink-0" />
                  {b.what_is_blocked?.[0] || b.action || JSON.stringify(b)}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}

export default function PhaseCompletionPanel() {
  const { phaseSummary, dismissPhaseSummary } = useAssessment();

  if (!phaseSummary) return null;

  const { phaseId, data, error, routing, completionFailed } = phaseSummary;
  const phaseName = PHASE_NAMES[phaseId] || phaseId.replace(/_/g, ' ');
  const isLoading = !data && !error;

  return (
    // Fixed full-screen overlay
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4
                    bg-black/70 backdrop-blur-sm animate-fadeIn">

      <div className="relative w-full max-w-lg bg-gray-900 border border-gray-700/60
                      rounded-2xl shadow-2xl shadow-black/60 overflow-hidden">

        {/* Top accent stripe */}
        <div className="h-1 w-full bg-gradient-to-r from-cyan-500 via-purple-500 to-pink-500" />

        <div className="p-8">
          {/* Header */}
          <div className="flex items-center gap-3 mb-6">
            <div className={`flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-xl border ${
              completionFailed
                ? 'border-amber-500/30 bg-amber-500/15'
                : 'border-emerald-500/30 bg-emerald-500/15'
            }`}>
              {completionFailed
                ? <AlertTriangle className="h-5 w-5 text-amber-300" aria-hidden="true" />
                : <CheckCircle className="h-5 w-5 text-emerald-400" />}
            </div>
            <div>
              <p className="text-xs text-gray-500 uppercase tracking-widest font-medium">
                {completionFailed ? 'Completion not confirmed' : 'Phase Complete'}
              </p>
              <h2 className="text-lg font-bold text-white leading-tight">{phaseName}</h2>
            </div>

            {/* AI badge */}
            {!completionFailed && <div className="ml-auto flex items-center gap-1.5 px-2.5 py-1 rounded-lg
                            bg-purple-500/10 border border-purple-500/20">
              <Sparkles className="h-3 w-3 text-purple-400" />
              <span className="text-[10px] text-purple-400 font-medium uppercase tracking-wider">AI Analysis</span>
            </div>}
          </div>

          {/* Loading state */}
          {isLoading ? (
            <div className="flex flex-col items-center justify-center py-10 gap-3">
              <Loader2 className="h-8 w-8 text-cyan-500 animate-spin" />
              <p className="text-sm text-gray-500">Generating your phase insights…</p>
            </div>
          ) : error ? (
            <div className="rounded-xl border border-amber-500/25 bg-amber-500/10 p-4" role="alert">
              <div className="flex items-start gap-3">
                <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-300" aria-hidden="true" />
                <div>
                  <p className="text-sm font-semibold text-amber-100">
                    {completionFailed ? 'Phase completion was not saved' : 'Phase insights are temporarily unavailable'}
                  </p>
                  <p className="mt-1 text-sm leading-relaxed text-amber-100/75">{error}</p>
                </div>
              </div>
            </div>
          ) : (
            <>
              {/* Score + headline */}
              <div className="flex items-center gap-4 mb-4">
                <div className={`flex-shrink-0 px-4 py-2 rounded-xl border text-center ${scoreBg(data.score)}`}>
                  <div className={`text-2xl font-bold tabular-nums ${scoreColorClass(data.score)}`}>
                    {data.score}
                  </div>
                  <div className="text-[10px] text-gray-500 uppercase tracking-wide">Score</div>
                </div>
                <p className="text-base font-semibold text-white leading-snug flex-1">
                  {data.headline}
                </p>
              </div>

              {/* Summary */}
              <p className="text-sm text-gray-400 leading-relaxed mb-5">
                {data.summary}
              </p>

              {/* Key findings */}
              {data.key_findings?.length > 0 && (
                <div className="mb-5">
                  <p className="text-xs font-semibold text-gray-500 uppercase tracking-widest mb-2">
                    Key Findings
                  </p>
                  <ul className="space-y-2">
                    {data.key_findings.map((finding, i) => (
                      <li key={i} className="flex gap-2 text-sm text-gray-300">
                        <span className="flex-shrink-0 mt-0.5 w-4 h-4 rounded-full bg-cyan-500/15
                                         border border-cyan-500/30 flex items-center justify-center
                                         text-[9px] font-bold text-cyan-400">
                          {i + 1}
                        </span>
                        <span>{finding}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Next focus */}
              {data.next_focus && (
                <div className="px-4 py-3 rounded-xl bg-yellow-500/5 border border-yellow-500/15 mb-4">
                  <p className="text-xs font-semibold text-yellow-500/70 uppercase tracking-wide mb-1">
                    Next Focus
                  </p>
                  <p className="text-sm text-yellow-200/80">{data.next_focus}</p>
                </div>
              )}

              {/* Routing decision panel */}
              <RoutingPanel routing={routing} />
            </>
          )}

          {/* Continue button */}
          <button
            type="button"
            onClick={dismissPhaseSummary}
            disabled={isLoading}
            className="w-full mt-6 flex items-center justify-center gap-2 px-6 py-3 rounded-xl
                       bg-gradient-to-r from-cyan-500 to-purple-500
                       hover:from-cyan-400 hover:to-purple-400
                       disabled:opacity-50 disabled:cursor-not-allowed
                       text-white font-semibold shadow-lg shadow-cyan-500/20
                       transition-all duration-200"
          >
            {isLoading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Analysing…
              </>
            ) : (
              <>
                {completionFailed ? 'Close' : 'Continue'}
                <ArrowRight className="h-4 w-4" />
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}


