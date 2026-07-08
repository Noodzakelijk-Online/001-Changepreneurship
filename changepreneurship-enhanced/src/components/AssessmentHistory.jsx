import React from "react";
import { useVentureState } from "../contexts/VentureStateContext";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card.jsx";
import { Progress } from "@/components/ui/progress.jsx";

// Phase ID → display name (canonical order, matches CEO doc Section 3)
const PHASES = [
  { id: "self_discovery",               name: "Self Discovery" },
  { id: "idea_discovery",               name: "Idea Discovery" },
  { id: "market_research",              name: "Market Research" },
  { id: "business_pillars",             name: "Business Pillars" },
  { id: "product_concept_testing",      name: "Product Concept Testing" },
  { id: "business_development",         name: "Business Development" },
  { id: "business_prototype_testing",   name: "Business Prototype Testing" },
];

// QF-8: canonical status vocabulary — must match VentureStateService outputs
const STATUS_LABEL = {
  VALIDATED_COMPLETE: "Validated",
  DRAFT_COMPLETE:     "Draft complete",
  IN_PROGRESS:        "In progress",
  STALE:              "Stale",
  BLOCKED:            "Blocked",
  NOT_STARTED:        "Not started",
};

const AssessmentHistory = () => {
  const { phaseGates } = useVentureState();

  return (
    <div className="min-h-screen bg-gray-900 text-white flex items-center justify-center">
      <Card className="w-full max-w-3xl">
        <CardHeader>
          <CardTitle>Assessment History</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            {PHASES.map((phase) => {
              const gate = Object.values(phaseGates || {}).find(g => g.phase_id === phase.id) || {}
              const status = gate.status || "NOT_STARTED"
              const pct = gate.progress_percentage ?? 0
              const label = STATUS_LABEL[status] ?? status.replace(/_/g, " ").toLowerCase()
              return (
                <div key={phase.id} className="space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-medium">{phase.name}</span>
                    <span className="text-sm">{label}</span>
                  </div>
                  <Progress value={pct} className="h-2" />
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>
    </div>
  );
};

export default AssessmentHistory;

