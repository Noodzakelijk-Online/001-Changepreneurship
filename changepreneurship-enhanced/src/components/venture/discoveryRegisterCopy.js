// Shared labels only; kind-specific copy and review logic stay in lazy entries.
export const REGISTER_COPY = {
  "en": {
    "select": "Case to work on",
    "untitled": "Untitled case",
    "repair": "Some saved details need repair. Editing another answer keeps the original data; invalid records are not silently discarded.",
    "schemaError": "The questions for this component could not be loaded safely. Refresh the component list; your draft is unchanged.",
    "limit": "cases; maximum 50",
    "choose": "Not yet answered",
    "removeTitle": "Remove this case from the draft",
    "remove": "Remove selected case",
    "removeHint": "This changes your draft only until you save. Linked customer groups may require review. Existing retained history is unchanged."
  },
  "nl": {
    "select": "Dossier om aan te werken",
    "untitled": "Dossier zonder naam",
    "repair": "Sommige opgeslagen details vragen herstel. Een ander antwoord wijzigen bewaart de oorspronkelijke gegevens; ongeldige dossiers worden niet stilzwijgend weggegooid.",
    "schemaError": "De vragen voor deze component konden niet veilig worden geladen. Vernieuw de componentenlijst; je concept is ongewijzigd.",
    "limit": "dossiers; maximaal 50",
    "choose": "Nog niet beantwoord",
    "removeTitle": "Dit dossier uit het concept verwijderen",
    "remove": "Geselecteerd dossier verwijderen",
    "removeHint": "Dit verandert alleen je concept totdat je opslaat. Gekoppelde klantgroepen kunnen herbeoordeling vragen. Bestaande bewaarde geschiedenis verandert niet."
  }
}
export const COMMON_FIELDS_NL = {
  "title": "Korte naam",
  "finding": "Wat zeggen de waarnemingen?",
  "finding_reason": "Leg je interpretatie en de beperkingen uit",
  "observed_on": "Datum van de waarneming",
  "review_on": "Datum voor herbeoordeling",
  "dependency_relation_ids": "Geselecteerde componentverbindingen"
}
export const COMMON_OPTIONS_NL = {
  "unknown": "Nog niet vastgesteld",
  "supports": "Gerapporteerde steun",
  "mixed": "Gemengde waarnemingen",
  "contradicts": "Gerapporteerde tegenspraak",
  "commercial": "Door klanten betaalde verkoop",
  "noncommercial": "Subsidies, donaties of publieke financiering",
  "planned": "Gepland, nog niet uitgevoerd",
  "running": "In uitvoering",
  "observed": "Waarnemingen vastgelegd"
}
export const COMMON_ISSUES = {
  "contradiction_reported": [
    "Contradictory observations have been reported.",
    "Er zijn tegenstrijdige waarnemingen gemeld."
  ],
  "mixed_findings": [
    "The reported findings are mixed.",
    "De gerapporteerde bevindingen zijn gemengd."
  ],
  "finding_not_established": [
    "No observation-based finding has been established.",
    "Er is nog geen bevinding op basis van waarnemingen vastgelegd."
  ],
  "review_due": [
    "The review date has been reached.",
    "De herbeoordelingsdatum is bereikt."
  ],
  "needs_evidence": [
    "Link current direct observations; source labels alone are not validation.",
    "Koppel actuele directe waarnemingen; een bronlabel is geen validatie."
  ],
  "needs_input": [
    "Some core details still need an answer.",
    "Enkele kerngegevens vragen nog een antwoord."
  ],
  "dependency_needs_review": [
    "Review the selected component connections.",
    "Beoordeel de geselecteerde componentverbindingen."
  ],
  "dependency_unavailable": [
    "A selected connection is unavailable; explicitly remove or restore it.",
    "Een geselecteerde verbinding ontbreekt; verwijder of herstel die expliciet."
  ],
  "dependency_structure_malformed": [
    "Saved connection details need repair; nothing has been discarded.",
    "Opgeslagen verbindingsdetails vragen herstel; niets is verwijderd."
  ]
}

