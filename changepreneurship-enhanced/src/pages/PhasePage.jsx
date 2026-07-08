import React, { useEffect, useState, useCallback } from "react";
import { useParams, Navigate, useNavigate } from "react-router-dom";
import { fetchPhase, fetchTab } from "../api.js";
import SectionView from "../components/SectionView.jsx";
import { useVentureState } from "../contexts/VentureStateContext.jsx";
import apiService from "../services/api.js";

/** Map phase slug → phase number for routing evaluate */
const PHASE_NUMS = {
  self_discovery: 1, idea_discovery: 2, market_research: 3,
  business_pillars: 4, product_concept_testing: 5,
  business_development: 6, business_prototype_testing: 7,
};

export default function PhasePage() {
  const { phaseId, tabId, sectionId } = useParams();
  const navigate = useNavigate();
  const [phase, setPhase] = useState(null);
  const [tab, setTab] = useState(null);
  // TASK-22: gate warning
  const { phaseGates } = useVentureState();
  // TASK-15: PathDecisionEngine routing decision
  const [routingDecision, setRoutingDecision] = useState(null);
  const [routingDismissed, setRoutingDismissed] = useState(false);

  useEffect(() => {
    fetchPhase(phaseId).then(setPhase);
  }, [phaseId]);

  useEffect(() => {
    fetchTab(phaseId, tabId).then(setTab);
  }, [phaseId, tabId]);

  // TASK-15: Evaluate routing on mount; reset on phaseId change
  useEffect(() => {
    setRoutingDecision(null);
    setRoutingDismissed(false);
    const phaseNum = PHASE_NUMS[phaseId] || 1;
    apiService.evaluateRouting({}, phaseNum)
      .then(res => {
        if (res?.success && res.data?.category && res.data.category !== 'CONTINUE') {
          if (res.data.category === 'STABILIZE') {
            navigate('/prepare');
          } else {
            setRoutingDecision(res.data);
          }
        }
      })
      .catch(() => { /* non-blocking */ });
  }, [phaseId]);

  if (!phase || !tab) return (
    <div className="min-h-screen bg-black text-white flex items-center justify-center">
      <p className="text-gray-400">Loading...</p>
    </div>
  );
  if (!phase.tabs) return <Navigate to="/" replace />;

  // TASK-22: show gate warning when evidence requirements not yet met
  const gate = phaseGates?.[phaseId];
  const validationMissing = gate?.validation_missing || [];
  const isDraftComplete = gate?.status === 'DRAFT_COMPLETE';

  return (
    <div className="min-h-screen bg-black text-white p-4 space-y-4">
      <h1 className="text-xl font-bold bg-gradient-to-r from-cyan-400 to-purple-400 bg-clip-text text-transparent">
        {phase.title} / {tab.title}
      </h1>
      {/* TASK-22: Evidence gate warning — visible when phase is DRAFT_COMPLETE (form done, evidence missing) */}
      {isDraftComplete && validationMissing.length > 0 && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-300" data-testid="gate-warning">
          ⚠ {validationMissing[0]}
        </div>
      )}
      {/* TASK-15: Routing decision card — shown for VALIDATE, REFER, PAUSE categories */}
      {routingDecision && !routingDismissed && (
        <RoutingDecisionCard decision={routingDecision} onDismiss={() => setRoutingDismissed(true)} />
      )}
      <SectionView phaseId={phaseId} tabId={tabId} sectionId={sectionId} />
    </div>
  );
}

/** TASK-15: Inline routing decision card for non-CONTINUE decisions */
function RoutingDecisionCard({ decision, onDismiss }) {
  const STYLE_MAP = {
    VALIDATE: { border: 'border-blue-500/30', bg: 'bg-blue-500/10', text: 'text-blue-300', icon: 'ℹ' },
    REFER:    { border: 'border-amber-500/30', bg: 'bg-amber-500/10', text: 'text-amber-300', icon: '→' },
    PAUSE:    { border: 'border-orange-500/30', bg: 'bg-orange-500/10', text: 'text-orange-300', icon: '⏸' },
  };
  const style = STYLE_MAP[decision.category] || STYLE_MAP.VALIDATE;
  const msg = decision.reroute_message?.full_text || decision.next_action?.description || 'Review your progress before continuing.';

  return (
    <div
      className={`rounded-lg border ${style.border} ${style.bg} px-3 py-2 text-xs ${style.text} flex items-start justify-between gap-2`}
      data-testid="routing-decision-card"
    >
      <span>{style.icon} <strong>{decision.category}:</strong> {msg}</span>
      <button
        onClick={onDismiss}
        className="shrink-0 opacity-60 hover:opacity-100 text-current"
        aria-label="Dismiss routing advice"
      >✕</button>
    </div>
  );
}

