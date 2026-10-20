import React from "react";
import { useVentureState } from "../contexts/VentureStateContext";
import { useI18n } from "../contexts/I18nContext.jsx";
import { journeyStages } from "../lib/journeyPresentation.js";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card.jsx";
import { Progress } from "@/components/ui/progress.jsx";

// QF-8: canonical status vocabulary — must match VentureStateService outputs
const STATUS_LABEL = {
  VALIDATED_COMPLETE: ["Onderbouwd afgerond", "Validated complete"],
  DRAFT_COMPLETE:     ["Concept klaar · bewijs nodig", "Draft ready · evidence needed"],
  IN_PROGRESS:        ["In uitvoering", "In progress"],
  STALE:              ["Opnieuw beoordelen", "Needs review"],
  BLOCKED:            ["Nog vergrendeld", "Not unlocked yet"],
  NOT_STARTED:        ["Nog te verkennen", "Not explored yet"],
};

const AssessmentHistory = () => {
  const { phaseGates, isLoading, refresh } = useVentureState();
  const { locale } = useI18n();
  const text = (nl, en) => locale === 'nl' ? nl : en;
  const loaded = Object.keys(phaseGates || {}).length > 0;

  return (
    <div className="cp-page">
      <header className="cp-page-heading"><div><h1>{text('Je eerdere stappen', 'Journey history')}</h1><p>{text('Bekijk de vastgelegde status van iedere stap. Een concept is nog geen onderbouwd resultaat.', 'Review the recorded status of each step. A draft is not a validated completion.')}</p></div></header>
      {!loaded ? <div role="status" className="cp-status-note"><p>{isLoading ? text('Je voortgang wordt geladen…', 'Loading your progress…') : text('Je voortgang kon niet worden gecontroleerd.', 'Your progress could not be verified.')}</p>{!isLoading && <button className="cp-text-action" type="button" onClick={refresh}>{text('Opnieuw proberen', 'Try again')}</button>}</div> : <Card className="w-full max-w-3xl bg-card">
        <CardHeader>
          <CardTitle>{text('Vastgelegde voortgang', 'Recorded progress')}</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            {journeyStages.map((phase) => {
              const gate = phaseGates[phase.id] || Object.values(phaseGates || {}).find(g => g.phase_id === phase.id)
              const status = gate?.status
              const pct = Number.isFinite(gate?.progress_percentage) ? Math.max(0, Math.min(100, gate.progress_percentage)) : null
              const label = STATUS_LABEL[status] ? text(...STATUS_LABEL[status]) : text('Nog niet gecontroleerd', 'Not yet verified')
              return (
                <div key={phase.id} className="space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-medium">{text(phase.nl, phase.en)}</span>
                    <span className="text-sm">{label}</span>
                  </div>
                  {pct !== null && <Progress value={pct} aria-label={text(phase.nl, phase.en)} className="h-2" />}
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>}
    </div>
  );
};

export default AssessmentHistory;
