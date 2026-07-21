/**
 * StabilizationTrack — shown when a HARD_STOP / Level 4-5 blocker is detected.
 *
 * CEO doc Section 4.3: "When a hard blocker exists, the platform pivots the user
 * into a Stabilization Track — a concrete sequence of tasks to resolve the issue
 * before attempting further progress."
 *
 * Shown inside PhaseGate when the routing decision returns a hard blocker,
 * or from the dashboard when the user navigates to a blocked phase.
 *
 * Props:
 *   blockerType : 'FINANCIAL' | 'TIME' | 'HEALTH' | 'LEGAL' | 'CLARITY' | string
 *   blockerNote : string  (human-readable reason from backend)
 *   phaseId     : string  (which phase triggered the block)
 *   onDismiss   : () => void
 */
import { useState } from 'react';
import { CheckSquare, Square, ChevronDown, ChevronUp, ExternalLink, ArrowLeft } from 'lucide-react';

// ─── Task definitions per blocker type ───────────────────────────────────────
const TRACKS = {
  FINANCIAL: {
    icon: '💰',
    title: 'Financial Stabilization Track',
    intro: 'Building a venture with acute financial pressure rarely works. Complete these steps to create enough runway.',
    tasks: [
      { id: 'f1', text: 'Calculate your minimum viable monthly expenses (not desired — minimum).' },
      { id: 'f2', text: 'Identify your runway: months until you run out of money at current burn.' },
      { id: 'f3', text: 'List 3 income options that could extend runway by 3+ months.' },
      { id: 'f4', text: 'Explore one freelance or consulting opportunity in your existing skill set.' },
      { id: 'f5', text: 'Set a specific financial trigger: "I can restart Changepreneurship when ___."' },
      { id: 'f6', text: 'Schedule a weekly 30-min financial review cadence.' },
    ],
    resources: [
      { label: 'Personal finance spreadsheet (template)', url: '#' },
      { label: 'Emergency fund strategies', url: '#' },
    ],
  },
  TIME: {
    icon: '⏳',
    title: 'Time & Capacity Track',
    intro: 'Entrepreneurship needs protected hours. Without them, you will make progress only to lose it. Let\'s fix capacity first.',
    tasks: [
      { id: 't1', text: 'Track your actual weekly hours for one week — no guessing.' },
      { id: 't2', text: 'Identify 3 activities that consume time without advancing your goals.' },
      { id: 't3', text: 'Block a minimum of 5 hours per week as protected venture time.' },
      { id: 't4', text: 'Communicate to people in your life that those hours are unavailable.' },
      { id: 't5', text: 'Define what "enough capacity" looks like before re-engaging the platform.' },
    ],
    resources: [],
  },
  HEALTH: {
    icon: '🩺',
    title: 'Health & Wellbeing Track',
    intro: 'Your wellbeing isn\'t a side issue — it\'s a venture risk. Address the underlying issues before pushing forward.',
    tasks: [
      { id: 'h1', text: 'Speak to a healthcare provider or counsellor about your current state.' },
      { id: 'h2', text: 'Identify one daily habit that would materially improve your energy or mood.' },
      { id: 'h3', text: 'Set a specific milestone that marks "ready to re-engage" (e.g., 3 weeks of good sleep).' },
      { id: 'h4', text: 'Tell someone you trust about this decision — accountability matters.' },
    ],
    resources: [],
  },
  LEGAL: {
    icon: '⚖️',
    title: 'Legal Clarity Track',
    intro: 'Unresolved legal uncertainty is a venture-stopper. Do not proceed until these are addressed.',
    tasks: [
      { id: 'l1', text: 'List every legal uncertainty affecting your venture or personal situation.' },
      { id: 'l2', text: 'Identify the specific legal professional or resource needed for each item.' },
      { id: 'l3', text: 'Consult a lawyer or appropriate authority for items that cannot be self-resolved.' },
      { id: 'l4', text: 'Document the outcome of each item and update your venture plan accordingly.' },
    ],
    resources: [],
  },
  CLARITY: {
    icon: '🧭',
    title: 'Strategic Clarity Track',
    intro: 'There are fundamental contradictions in your current thinking. Resolve these before continuing.',
    tasks: [
      { id: 'c1', text: 'List the specific contradictions identified by the platform.' },
      { id: 'c2', text: 'For each contradiction, decide which of the two answers is more true — not which is more attractive.' },
      { id: 'c3', text: 'Update your assessment responses to reflect your honest current reality.' },
      { id: 'c4', text: 'Talk through your thinking with someone who will challenge you, not just validate you.' },
      { id: 'c5', text: 'Re-submit the assessment with updated, consistent responses.' },
    ],
    resources: [],
  },
};

const DEFAULT_TRACK = {
  icon: '🚧',
  title: 'Stabilization Track',
  intro: 'A critical issue is blocking your progress. Work through these steps before continuing.',
  tasks: [
    { id: 'd1', text: 'Re-read the blocker description and understand why the platform flagged it.' },
    { id: 'd2', text: 'Identify the single most important action you could take this week to address it.' },
    { id: 'd3', text: 'Take that action and return to the platform with updated information.' },
  ],
  resources: [],
};

export default function StabilizationTrack({ blockerType, blockerNote, phaseId: _phaseId, onDismiss }) {
  const track = TRACKS[blockerType?.toUpperCase()] || DEFAULT_TRACK;

  const [checked, setChecked]     = useState(new Set());
  const [expanded, setExpanded]   = useState(true);

  const toggle = (id) => setChecked(prev => {
    const next = new Set(prev);
    next.has(id) ? next.delete(id) : next.add(id);
    return next;
  });

  const doneCount = checked.size;
  const total     = track.tasks.length;
  const pct       = Math.round((doneCount / total) * 100);
  const allDone   = doneCount === total;

  return (
    <div className="rounded-xl border border-orange-500/20 bg-orange-950/20 overflow-hidden">

      {/* Header */}
      <button
        onClick={() => setExpanded(e => !e)}
        className="w-full flex items-center gap-3 px-5 py-4 text-left hover:bg-white/[0.02] transition-colors"
      >
        <span className="text-xl">{track.icon}</span>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-semibold text-orange-200">{track.title}</p>
          <p className="text-xs text-orange-400/70 mt-0.5">{doneCount}/{total} steps completed</p>
        </div>
        {expanded ? <ChevronUp className="h-4 w-4 text-slate-500" /> : <ChevronDown className="h-4 w-4 text-slate-500" />}
      </button>

      {/* Progress bar */}
      <div className="h-0.5 bg-slate-800">
        <div
          className="h-full bg-gradient-to-r from-orange-500 to-amber-400 transition-all duration-500"
          style={{ width: `${pct}%` }}
        />
      </div>

      {expanded && (
        <div className="px-5 py-4 space-y-4">

          {/* Blocker note */}
          {blockerNote && (
            <div className="rounded-lg bg-red-950/40 border border-red-500/20 px-4 py-3">
              <p className="text-xs text-red-300 leading-relaxed"><strong>What the platform detected:</strong> {blockerNote}</p>
            </div>
          )}

          {/* Intro */}
          <p className="text-xs text-slate-400 leading-relaxed">{track.intro}</p>

          {/* Task checklist */}
          <ul className="space-y-2">
            {track.tasks.map((task) => {
              const done = checked.has(task.id);
              return (
                <li key={task.id}>
                  <button
                    onClick={() => toggle(task.id)}
                    className="flex items-start gap-2.5 w-full text-left group"
                  >
                    {done
                      ? <CheckSquare className="h-4 w-4 text-green-500 shrink-0 mt-0.5" />
                      : <Square className="h-4 w-4 text-slate-600 shrink-0 mt-0.5 group-hover:text-slate-400 transition-colors" />
                    }
                    <span className={`text-xs leading-relaxed transition-colors ${done ? 'text-slate-500 line-through' : 'text-slate-300 group-hover:text-white'}`}>
                      {task.text}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>

          {/* Resources */}
          {track.resources.length > 0 && (
            <div className="space-y-1.5">
              <p className="text-[11px] font-medium text-slate-500 uppercase tracking-wide">Resources</p>
              {track.resources.map((r, i) => (
                <a
                  key={i}
                  href={r.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center gap-1.5 text-xs text-indigo-400 hover:text-indigo-300 transition-colors"
                >
                  <ExternalLink className="h-3 w-3" />
                  {r.label}
                </a>
              ))}
            </div>
          )}

          {/* CTA */}
          {allDone ? (
            <div className="rounded-lg bg-green-950/30 border border-green-500/20 px-4 py-3 flex items-center gap-3">
              <span className="text-lg">✅</span>
              <div>
                <p className="text-xs font-semibold text-green-300">All steps completed</p>
                <p className="text-xs text-green-500/70 mt-0.5">Return to the assessment and update your responses.</p>
              </div>
              {onDismiss && (
                <button
                  onClick={onDismiss}
                  className="ml-auto px-3 py-1.5 rounded-lg bg-green-500/20 hover:bg-green-500/30 text-green-300 text-xs font-medium transition-colors"
                >
                  Continue
                </button>
              )}
            </div>
          ) : (
            onDismiss && (
              <button
                onClick={onDismiss}
                className="flex items-center gap-1.5 text-xs text-slate-500 hover:text-slate-300 transition-colors"
              >
                <ArrowLeft className="h-3 w-3" />
                Back (I'll return when ready)
              </button>
            )
          )}
        </div>
      )}
    </div>
  );
}
