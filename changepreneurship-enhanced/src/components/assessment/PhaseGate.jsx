/**
 * PhaseGate — hard-blocks access to a locked phase.
 *
 * CEO doc (Section 2.5 failure #2): "The platform fails if it allows a user to
 * proceed normally while a serious blocker is present."
 *
 * Shows:
 *  - Which phase is locked and why
 *  - Which previous phase must be completed first (with its current % progress)
 *  - CTA to go to the prerequisite phase
 *  - CTA to go back to the phase picker
 */
import { Lock, ArrowRight, CheckCircle2, ChevronLeft, AlertTriangle } from 'lucide-react';
import { useNavigate } from 'react-router';
import { PHASES } from '../../lib/assessmentPhases.js';
import StabilizationTrack from './StabilizationTrack.jsx';

// Phase display metadata (icon colour, description)
const PHASE_META = {
  self_discovery:            { color: ' ',    label: 'Self Discovery' },
  idea_discovery:            { color: ' ',   label: 'Idea Discovery' },
  market_research:           { color: ' to-teal-500',    label: 'Market Research' },
  business_pillars:          { color: ' ',   label: 'Business Pillars' },
  product_concept_testing:   { color: ' ', label: 'Concept Testing' },
  business_development:      { color: ' ',   label: 'Business Development' },
  business_prototype_testing:{ color: ' ',      label: 'Prototype Testing' },
};

const PHASE_ORDER = [
  'self_discovery',
  'idea_discovery',
  'market_research',
  'business_pillars',
  'product_concept_testing',
  'business_development',
  'business_prototype_testing',
];

export default function PhaseGate({ phaseId, progress: _progress, getProgress, onBack, onSelectPhase, blockerType, blockerNote }) {
  const navigate = useNavigate();

  const phaseIndex = PHASE_ORDER.indexOf(phaseId);
  const prevPhaseId = phaseIndex > 0 ? PHASE_ORDER[phaseIndex - 1] : null;
  const prevMeta    = prevPhaseId ? PHASE_META[prevPhaseId] : null;
  const prevPct     = prevPhaseId ? (getProgress ? getProgress(prevPhaseId) : 0) : 0;
  const prevSlug    = prevPhaseId ? PHASES.find(p => p.id === prevPhaseId)?.slug : null;

  const lockedMeta  = PHASE_META[phaseId] || {};
  const lockedLabel = lockedMeta.label || phaseId;
  const phaseNum    = phaseIndex + 1;
  const prevNum     = phaseIndex;

  return (
    <div className="min-h-[70vh] flex items-center justify-center px-6 py-16">
      <div className="max-w-lg w-full">

        {/* Lock badge */}
        <div className="flex justify-center mb-8">
          <div className="relative">
            <div className={`w-20 h-20 rounded-2xl bg-card ${lockedMeta.color || ' '} opacity-20 absolute inset-0`} />
            <div className="w-20 h-20 rounded-2xl border border-border bg-card flex items-center justify-center relative">
              <Lock className="h-8 w-8 text-muted-foreground" />
            </div>
          </div>
        </div>

        {/* Heading */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-card border border-border mb-4">
            <AlertTriangle className="h-3.5 w-3.5 text-amber-800" />
            <span className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">Phase {phaseNum} — Locked</span>
          </div>
          <h2 className="text-2xl font-bold text-foreground mb-3">{lockedLabel} is not yet accessible</h2>
          <p className="text-muted-foreground text-sm leading-relaxed">
            This platform guides you through a structured journey. Each phase unlocks only after the previous one is complete —
            so that your work builds on validated evidence, not assumptions.
          </p>
        </div>

        {/* What needs to happen */}
        {prevPhaseId && (
          <div className="bg-card border border-border rounded-2xl p-5 mb-6">
            <div className="flex items-start gap-4">
              <div className={`w-10 h-10 rounded-xl bg-primary ${prevMeta?.color} flex items-center justify-center shrink-0`}>
                <span className="text-foreground text-sm font-bold">{prevNum}</span>
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center justify-between mb-1">
                  <span className="text-sm font-semibold text-foreground">{prevMeta?.label}</span>
                  {prevPct >= 100 ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-700" />
                  ) : (
                    <span className="text-xs text-muted-foreground">{Math.round(prevPct)}% done</span>
                  )}
                </div>
                <p className="text-xs text-muted-foreground mb-3">Complete this phase first to unlock {lockedLabel}</p>
                {/* Progress bar */}
                <div className="w-full h-1.5 bg-card rounded-full overflow-hidden">
                  <div
                    className={`h-full rounded-full bg-primary ${prevMeta?.color} transition-all`}
                    style={{ width: `${Math.min(100, prevPct)}%` }}
                  />
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Why this matters */}
        <div className="bg-yellow-500/5 border border-yellow-500/15 rounded-xl px-4 py-3 mb-6">
          <p className="text-xs text-amber-800 leading-relaxed">
            <strong className="text-amber-800">Why is this locked?</strong>{' '}
            Moving forward without completing earlier phases creates gaps in your venture's foundation.
            Phase {prevNum} produces evidence and decisions that Phase {phaseNum} directly depends on.
          </p>
        </div>

        {/* Stabilization Track — shown if a hard blocker exists */}
        {blockerType && (
          <div className="mb-6">
            <StabilizationTrack
              blockerType={blockerType}
              blockerNote={blockerNote}
              phaseId={phaseId}
              onDismiss={onBack || (() => navigate('/assessment'))}
            />
          </div>
        )}

        {/* Actions */}
        <div className="flex flex-col gap-3">
          {prevSlug && (
            <button
              onClick={() => {
                if (onSelectPhase) {
                  onSelectPhase(prevPhaseId);
                } else {
                  navigate(`/assessment/${prevSlug}`);
                }
              }}
              className={`w-full flex items-center justify-center gap-2 py-3 px-4 rounded-xl bg-primary ${prevMeta?.color} text-foreground font-semibold text-sm hover:opacity-90 transition-opacity shadow-lg`}
            >
              Continue Phase {prevNum}: {prevMeta?.label}
              <ArrowRight className="h-4 w-4" />
            </button>
          )}
          <button
            onClick={onBack || (() => navigate('/assessment'))}
            className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl border border-border text-muted-foreground hover:text-foreground hover:border-border text-sm transition-colors"
          >
            <ChevronLeft className="h-4 w-4" />
            Back to all phases
          </button>
        </div>
      </div>
    </div>
  );
}
