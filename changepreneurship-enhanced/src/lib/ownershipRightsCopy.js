export const OWNERSHIP_RIGHTS_COPY = {
  en: {
    title: 'Describe ownership arrangements and rights',
    intro: 'Keep the roles, contributions, intended rights and review conditions connected. Record what is planned separately from what is reported.',
    add: 'Add an ownership record', sourceLimit: 'Source links', choose: 'Choose a record type', select: 'Record', untitled: 'Ownership record', limit: 'of 50 records',
    repair: 'Some saved details need review before editing.', sources: 'Sources for this record', scopeDetails: 'Additional arrangement details',
    disclaimer: 'Use venture roles or neutral labels rather than personal names. Do not enter signatures, identity documents or sensitive private terms. Keep detailed financial assumptions in the existing linked financial model.',
    privacy: 'This is a working review, not a cap table or legal instrument. It does not confirm ownership, agreement, legal rights, tax treatment, voting power or financing suitability. Ask qualified legal and financial advisers to review formal arrangements.',
  },
  nl: {
    title: 'Beschrijf eigendomsafspraken en rechten',
    intro: 'Houd rollen, bijdragen, bedoelde rechten en beoordelingsvoorwaarden bij elkaar. Leg plannen apart vast van wat is gemeld.',
    add: 'Eigendomsregistratie toevoegen', sourceLimit: 'Bronkoppelingen', choose: 'Kies een type registratie', select: 'Registratie', untitled: 'Eigendomsregistratie', limit: 'van 50 registraties',
    repair: 'Enkele opgeslagen gegevens moeten eerst worden gecontroleerd.', sources: 'Bronnen bij deze registratie', scopeDetails: 'Aanvullende afspraakdetails',
    disclaimer: 'Gebruik rollen of neutrale aanduidingen in plaats van persoonsnamen. Vul geen handtekeningen, identiteitsdocumenten of gevoelige privévoorwaarden in. Bewaar uitgebreide financiële aannames in het bestaande gekoppelde financiële model.',
    privacy: 'Dit is een werkoverzicht, geen cap table of juridisch document. Het bevestigt geen eigendom, overeenkomst, juridische rechten, fiscale behandeling, stemrecht of geschiktheid van financiering. Laat formele afspraken beoordelen door bevoegde juridische en financiële adviseurs.',
  },
}

export const OWNERSHIP_RIGHTS_LABELS = {
  title: ['Working name', 'Werknaam'],
  record_type: ['What are you recording?', 'Wat leg je vast?'],
  ownership_state: ['Planned or reported status', 'Geplande of gemelde status'],
  venture_scope: ['Which venture and arrangement scope is this about?', 'Over welke onderneming en afspraak gaat dit?'],
  parties_or_roles: ['Which roles are involved? Use role labels, not personal names.', 'Welke rollen zijn betrokken? Gebruik rolaanduidingen, geen persoonsnamen.'],
  contribution_summary: ['What contribution or responsibility is expected or reported?', 'Welke bijdrage of verantwoordelijkheid is bedoeld of gemeld?'],
  economic_rights_summary: ['What economic rights or sharing terms are intended or reported?', 'Welke economische rechten of verdeelafspraken zijn bedoeld of gemeld?'],
  decision_rights_summary: ['What information or decision rights are described? Keep formal authority questions for review.', 'Welke informatie- of besluitrechten worden beschreven? Laat formele bevoegdheidsvragen beoordelen.'],
  change_and_transfer_terms: ['What conditions could change, transfer or end the arrangement?', 'Welke voorwaarden kunnen de afspraak wijzigen, overdragen of beëindigen?'],
  accountable_role: ['Which role will review this record?', 'Welke rol beoordeelt deze registratie?'],
  observed_condition: ['What was reportedly agreed or changed?', 'Wat is volgens de melding afgesproken of gewijzigd?'],
  observed_on: ['Date of reported arrangement or change', 'Datum van de gemelde afspraak of wijziging'],
  finding: ['Reported finding', 'Gemelde bevinding'],
  finding_reason: ['What does this report support, and what remains uncertain?', 'Wat ondersteunt deze melding en wat blijft onzeker?'],
  review_on: ['Review again by', 'Opnieuw beoordelen op'],
  dependency_relation_ids: ['Related venture components', 'Gerelateerde venturecomponenten'],
}

export const OWNERSHIP_RIGHTS_ENUMS = {
  record_type: {
    plan: ['Plan or proposal', 'Plan of voorstel'],
    reported_arrangement: ['Reported arrangement', 'Gemelde afspraak'],
    reported_change: ['Reported change', 'Gemelde wijziging'],
  },
  ownership_state: {
    unknown: ['Not yet known', 'Nog niet bekend'],
    being_discussed: ['Being discussed', 'In bespreking'],
    proposed: ['Proposed', 'Voorgesteld'],
    reported_agreed: ['Reported as agreed', 'Gemeld als afgesproken'],
    under_review: ['Under review', 'In beoordeling'],
    disputed: ['Reported as disputed', 'Gemeld als betwist'],
    ended: ['Reported as ended', 'Gemeld als beëindigd'],
  },
}

export const OWNERSHIP_RIGHTS_SECTIONS = {
  arrangement_and_scope: 'Arrangement and scope',
  contributions_and_rights: 'Contributions and rights described',
  reported_change_and_review: 'Reported changes and review',
}
export const OWNERSHIP_RIGHTS_SECTIONS_NL = {
  arrangement_and_scope: 'Afspraak en scope',
  contributions_and_rights: 'Beschreven bijdragen en rechten',
  reported_change_and_review: 'Gemelde wijzigingen en beoordeling',
}
