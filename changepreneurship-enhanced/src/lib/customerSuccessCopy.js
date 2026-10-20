export const CUSTOMER_SUCCESS_TOPICS = ["customer_acceptance","onboarding","implementation","configuration","training","activation","adoption","customer_education","support","service_desk","service_levels","complaint_management","incident_communication","service_recovery","customer_success_plans","health_scores","retention","renewal","churn_prevention","upselling_and_cross_selling","feedback","customer_advocacy","reference_customers","offboarding","data_export_and_deletion"]
export const CUSTOMER_SUCCESS_LABELS = {
"accountable_party": ["Who is accountable for this record?","Wie is verantwoordelijk voor dit dossier?"],
"customer_scope": ["Which customer group or non-identifying customer label does this cover?","Op welke klantgroep of niet-identificerende klantnaam heeft dit betrekking?"],
"offer_scope": ["Which offer does this service cover?","Op welk aanbod heeft deze dienstverlening betrekking?"],
"service_outcome": ["What outcome should the service help the customer achieve?","Welk resultaat moet de dienstverlening de klant helpen bereiken?"],
"version_scope": ["Which version or service period is covered?","Welke versie of dienstverleningsperiode valt hieronder?"],
"acceptance_criteria": ["Whose acceptance is assessed, of what, and against which criteria?","Wiens acceptatie wordt beoordeeld, waarvan en aan welke criteria?"],
"acceptance_approver": ["Who reportedly accepted what, and in which role?","Wie heeft wat naar verluidt geaccepteerd, en in welke rol?"],
"acceptance_scope": ["Exact scope and limits of the reported acceptance","Exacte afbakening en beperkingen van de gemelde acceptatie"],
"acceptance_origin": ["Origin of the reported acceptance","Herkomst van de gemelde acceptatie"],
"implementation_steps": ["Proposed implementation steps","Voorgestelde implementatiestappen"],
"entry_conditions": ["Conditions before this work can begin","Voorwaarden voordat dit werk kan beginnen"],
"exit_conditions": ["Conditions for considering this work finished","Voorwaarden om dit werk als afgerond te beschouwen"],
"handoff_owner": ["Who would be responsible for the handoff?","Wie zou verantwoordelijk zijn voor de overdracht?"],
"handoff_context": ["Scope and conditions of the handoff","Afbakening en voorwaarden van de overdracht"],
"activation_criteria": ["What would count as first meaningful use?","Wat zou als eerste betekenisvolle gebruik tellen?"],
"activation_observation": ["What was actually observed about activation?","Wat is daadwerkelijk over activatie waargenomen?"],
"adoption_criteria": ["What would count as sustained use?","Wat zou als blijvend gebruik tellen?"],
"adoption_observation": ["What was actually observed about adoption?","Wat is daadwerkelijk over blijvend gebruik waargenomen?"],
"service_target": ["Declared service target — not an observed result","Beschreven servicedoel — geen waargenomen resultaat"],
"service_scope": ["Who, what and which period the service target covers","Voor wie, wat en welke periode het servicedoel geldt"],
"service_measurement_window": ["Period used to observe service performance","Periode waarin dienstverlening is waargenomen"],
"service_measurement_method": ["How service performance was observed","Hoe dienstverlening is waargenomen"],
"service_observation": ["Service performance actually reported","Werkelijk gemelde dienstverlening"],
"issue_observation": ["What was actually observed about this issue?","Wat is daadwerkelijk over dit probleem waargenomen?"],
"issue_impact": ["Reported impact and who is affected","Gemelde impact en wie wordt geraakt"],
"response_plan": ["Proposed response — not a performed recovery","Voorgestelde reactie — geen uitgevoerd herstel"],
"response_owner": ["Who would review and own the proposed response?","Wie zou de voorgestelde reactie beoordelen en uitvoeren?"],
"communication_scope": ["Intended communication scope — no message sent","Beoogde communicatieafbakening — geen bericht verstuurd"],
"health_criteria": ["Criteria for describing the customer relationship","Criteria om de klantrelatie te beschrijven"],
"health_window": ["Period covered by the relationship assessment","Periode waarop de relatiebeoordeling betrekking heeft"],
"health_method": ["How the relationship assessment is made","Hoe de relatiebeoordeling tot stand komt"],
"health_assumptions": ["Assumptions and limits of the relationship assessment","Aannames en beperkingen van de relatiebeoordeling"],
"renewal_observation": ["What was reported about renewal?","Wat is over verlenging gemeld?"],
"relationship_scope": ["Exact relationship, period and proposed changes covered","Exacte relatie, periode en voorgestelde wijzigingen waarop dit betrekking heeft"],
"offboarding_scope": ["Exact scope of the proposed or reported conclusion","Exacte afbakening van de voorgestelde of gemelde afronding"],
"offboarding_owner": ["Who would handle this conclusion?","Wie zou deze afronding afhandelen?"],
"offboarding_observation": ["What was actually reported about offboarding?","Wat is daadwerkelijk over afronding gemeld?"],
"privacy_scope": ["Whose data and which requested operation are covered?","Om wiens gegevens en welke gevraagde handeling gaat het?"],
"privacy_owner": ["Who would handle this customer data request?","Wie zou dit klantgegevensverzoek afhandelen?"],
"privacy_basis": ["Reported basis and unresolved conditions for handling the request","Gemelde basis en onopgeloste voorwaarden voor afhandeling van het verzoek"],
"privacy_observation": ["What was externally reported about the data request?","Wat is extern over het gegevensverzoek gemeld?"],
"advocacy_scope": ["Scope of the proposed recommendation or reference","Afbakening van de voorgestelde aanbeveling of referentie"],
"permission_basis": ["Reported basis for using this recommendation or reference","Gemelde basis voor gebruik van deze aanbeveling of referentie"],
"permission_origin": ["Origin of the reported reference permission","Herkomst van de gemelde referentietoestemming"],
"observed_progress": ["Progress actually reported — separate from planned steps","Werkelijk gemelde voortgang — los van geplande stappen"],
"observation_limits": ["What the observations do not establish","Wat de waarnemingen niet aantonen"],
"record_type": ["What does this record describe?","Wat beschrijft dit dossier?"],
"process_state": ["Reported process stage","Gemelde procesfase"],
"acceptance_state": ["Reported acceptance within this scope","Gemelde acceptatie binnen deze afbakening"],
"activation_state": ["Reported activation","Gemelde activatie"],
"adoption_state": ["Reported adoption","Gemeld blijvend gebruik"],
"issue_state": ["Reported service-issue state","Gemelde status van het serviceprobleem"],
"renewal_state": ["Reported renewal state","Gemelde verlengingsstatus"],
"offboarding_state": ["Reported offboarding state","Gemelde afrondingsstatus"],
"privacy_state": ["Reported handling of the customer data request","Gemelde afhandeling van het klantgegevensverzoek"],
"privacy_request_kind": ["Which data operation is requested or reported?","Welke gegevenshandeling wordt gevraagd of gemeld?"],
"starts_on": ["Planned start date","Geplande startdatum"],
"target_on": ["Planned target date — not proof of completion or breach","Geplande streefdatum — geen bewijs van afronding of tekortkoming"],
"acceptance_on": ["Reported acceptance date","Gemelde acceptatiedatum"],
"acceptance_until": ["Reported acceptance end date","Gemelde einddatum van acceptatie"],
"activation_on": ["Activation observation date","Datum van de activatiewaarneming"],
"adoption_on": ["Adoption observation date","Datum van de waarneming over blijvend gebruik"],
"issue_on": ["Service-issue observation date","Waarnemingsdatum van het serviceprobleem"],
"renewal_on": ["Renewal observation date","Waarnemingsdatum van verlenging"],
"offboarding_on": ["Offboarding observation date","Waarnemingsdatum van afronding"],
"privacy_on": ["Customer data-request observation date","Waarnemingsdatum van het klantgegevensverzoek"],
"observed_on": ["Date of the reported observation","Datum van de gerapporteerde waarneming"],
"review_on": ["Human review date","Datum voor menselijke herbeoordeling"],
"finding": ["Reported interpretation","Gerapporteerde interpretatie"],
"finding_reason": ["Interpretation and its limitations","Interpretatie en beperkingen"],
  "customer_acceptance": [
    "Whose acceptance is needed and for what",
    "Wiens acceptatie is nodig en waarvoor"
  ],
  "onboarding": [
    "How a customer would get started",
    "Hoe een klant zou starten"
  ],
  "implementation": [
    "Implementation arrangements",
    "Afspraken over implementatie"
  ],
  "configuration": [
    "Configuration arrangements",
    "Afspraken over inrichting"
  ],
  "training": [
    "Training arrangements",
    "Afspraken over training"
  ],
  "activation": [
    "What first meaningful use would look like",
    "Hoe het eerste betekenisvolle gebruik eruitziet"
  ],
  "adoption": [
    "How sustained use would be understood",
    "Hoe blijvend gebruik wordt beoordeeld"
  ],
  "customer_education": [
    "How customers would learn to use the offer",
    "Hoe klanten het aanbod leren gebruiken"
  ],
  "support": [
    "How customers could receive support",
    "Hoe klanten ondersteuning kunnen krijgen"
  ],
  "service_desk": [
    "How service requests would be handled",
    "Hoe servicevragen worden afgehandeld"
  ],
  "service_levels": [
    "Declared service targets and their scope",
    "Beschreven servicedoelen en hun afbakening"
  ],
  "complaint_management": [
    "How complaints would be handled",
    "Hoe klachten worden afgehandeld"
  ],
  "incident_communication": [
    "Planned communication about incidents",
    "Geplande communicatie over incidenten"
  ],
  "service_recovery": [
    "Proposed service recovery",
    "Voorgesteld herstel van de dienstverlening"
  ],
  "customer_success_plans": [
    "Plans for the customer’s intended outcome",
    "Plannen voor het beoogde klantresultaat"
  ],
  "health_scores": [
    "How relationship condition would be assessed — no score calculated",
    "Hoe de relatie wordt beoordeeld — er wordt geen score berekend"
  ],
  "retention": [
    "How continuity of the relationship would be supported",
    "Hoe voortzetting van de relatie wordt ondersteund"
  ],
  "renewal": [
    "Renewal arrangements",
    "Afspraken over verlenging"
  ],
  "churn_prevention": [
    "How possible departure would be addressed",
    "Hoe mogelijk vertrek wordt besproken"
  ],
  "upselling_and_cross_selling": [
    "Possible additional or expanded offerings",
    "Mogelijk aanvullend of uitgebreid aanbod"
  ],
  "feedback": [
    "How customer feedback would be collected and interpreted",
    "Hoe klantfeedback wordt verzameld en geïnterpreteerd"
  ],
  "customer_advocacy": [
    "Customer advocacy plans — not permission to publish",
    "Plannen voor klantaanbevelingen — geen publicatietoestemming"
  ],
  "reference_customers": [
    "Reference-customer arrangements — not permission to name someone",
    "Afspraken over referentieklanten — geen toestemming om iemand te noemen"
  ],
  "offboarding": [
    "How the relationship would be concluded",
    "Hoe de relatie wordt afgerond"
  ],
  "data_export_and_deletion": [
    "How customer data requests would be handled — no operation here",
    "Hoe klantgegevensverzoeken worden afgehandeld — hier wordt niets uitgevoerd"
  ]
}
export const CUSTOMER_SUCCESS_SECTIONS_EN = { record_and_scope: 'Record, customer context and outcome', onboarding_and_adoption: 'Getting started and meaningful use', service_and_issues: 'Service and reported issues', relationship_and_health: 'Relationship, continuity and assessment', offboarding_and_privacy: 'Concluding service and data requests', review_and_connections: 'Review and connected context' }
export const CUSTOMER_SUCCESS_SECTIONS = { record_and_scope: 'Dossier, klantcontext en doel', onboarding_and_adoption: 'Start, inrichting en gebruik', service_and_issues: 'Dienstverlening en gemelde problemen', relationship_and_health: 'Relatie, voortzetting en beoordeling', offboarding_and_privacy: 'Afronding en gegevensverzoeken', review_and_connections: 'Herbeoordeling en verbonden context' }
export const CUSTOMER_SUCCESS_COPY = {
 en: { title: 'Customer onboarding, service and success', add: 'Add customer-service record', sources: 'Sources for this customer-service record', intro: 'Describe one repeatable service process, one customer relationship or one manually reported service case. Use a scoped, non-identifying label where possible. Start with the customer context, offer, intended outcome and accountable person; incomplete drafts can be saved.', disclaimer: 'Acceptance, activation, adoption, service issues, renewal, offboarding and data handling are independent reports. This record does not send messages, change an account, renew a service, issue compensation or export or delete data. Do not include passwords, recovery codes or unnecessary personal information.', acceptanceDetails: 'Process and reported acceptance details', setupDetails: 'Implementation, configuration, training and education', relationshipDetails: 'Continuity, expansion, advocacy and reference arrangements', review: 'Review customer-service records', reviewIntro: 'Review each reported condition against this record’s own sources. A sales agreement or payment does not establish customer acceptance or successful use. Dates indicate human review, not an automated reminder, a breach or a completed operation. No customer score is calculated.', unnamed: 'Untitled customer-service record', unsafe: 'The customer-service review could not be read safely. Your answers are unchanged; refresh before relying on it.' },
 nl: { title: 'Klantstart, dienstverlening en klantsucces', add: 'Klantservicedossier toevoegen', sources: 'Bronnen voor dit klantservicedossier', intro: 'Beschrijf één herhaalbaar dienstverleningsproces, één klantrelatie of één handmatig gemelde servicevraag. Gebruik waar mogelijk een afgebakende, niet-identificerende naam. Begin met klantcontext, aanbod, beoogd resultaat en verantwoordelijke; onvolledige concepten kunnen worden opgeslagen.', disclaimer: 'Acceptatie, activatie, gebruik, serviceproblemen, verlenging, afronding en gegevensafhandeling zijn afzonderlijke meldingen. Dit dossier verstuurt geen berichten, wijzigt geen account, verlengt geen dienst, kent geen compensatie toe en exporteert of verwijdert geen gegevens. Neem geen wachtwoorden, herstelcodes of onnodige persoonsgegevens op.', acceptanceDetails: 'Proces en gemelde acceptatiegegevens', setupDetails: 'Implementatie, inrichting, training en uitleg', relationshipDetails: 'Voortzetting, uitbreiding, aanbevelingen en referentieafspraken', review: 'Klantservicedossiers beoordelen', reviewIntro: 'Beoordeel iedere gemelde omstandigheid aan de hand van de eigen bronnen van dit dossier. Een verkoopovereenkomst of betaling toont geen klantacceptatie of succesvol gebruik aan. Data geven menselijke herbeoordeling aan, geen automatische herinnering, tekortkoming of uitgevoerde handeling. Er wordt geen klantscore berekend.', unnamed: 'Klantservicedossier zonder naam', unsafe: 'De klantservicebeoordeling kon niet veilig worden gelezen. Je antwoorden zijn ongewijzigd; vernieuw voordat je erop vertrouwt.' }
}
export const CUSTOMER_SUCCESS_ENUMS = {
  "record_type": {
    "unknown": [
      "Not established",
      "Nog niet vastgesteld"
    ],
    "process": [
      "Repeatable service process",
      "Herhaalbaar dienstverleningsproces"
    ],
    "customer_account": [
      "One scoped customer relationship",
      "Eén afgebakende klantrelatie"
    ],
    "service_case": [
      "One manually reported service case",
      "Eén handmatig gemelde servicevraag"
    ]
  },
  "process_state": {
    "unknown": [
      "Not established",
      "Nog niet vastgesteld"
    ],
    "planned": [
      "Planned process",
      "Gepland proces"
    ],
    "in_use": [
      "Process reported in use",
      "Proces als in gebruik gemeld"
    ],
    "paused": [
      "Process reported paused",
      "Proces als gepauzeerd gemeld"
    ],
    "retired": [
      "Process reported retired",
      "Proces als beëindigd gemeld"
    ]
  },
  "acceptance_state": {
    "unknown": [
      "Not established",
      "Nog niet vastgesteld"
    ],
    "proposed": [
      "Acceptance proposed",
      "Acceptatie voorgesteld"
    ],
    "reported_accepted": [
      "Acceptance reported — not activation or consent",
      "Acceptatie gemeld — geen activatie of toestemming"
    ],
    "restricted": [
      "Acceptance restrictions reported",
      "Acceptatiebeperkingen gemeld"
    ],
    "withdrawn": [
      "Acceptance reported withdrawn",
      "Acceptatie als ingetrokken gemeld"
    ]
  },
  "activation_state": {
    "unknown": [
      "Not established",
      "Nog niet vastgesteld"
    ],
    "planned": [
      "Activation planned",
      "Activatie gepland"
    ],
    "in_progress": [
      "Activation reported in progress",
      "Activatie als in uitvoering gemeld"
    ],
    "reported_active": [
      "First meaningful use reported — not independently verified",
      "Eerste betekenisvolle gebruik gemeld — niet onafhankelijk geverifieerd"
    ],
    "blocked": [
      "Activation reported blocked",
      "Activatie als geblokkeerd gemeld"
    ]
  },
  "adoption_state": {
    "unknown": [
      "Not established",
      "Nog niet vastgesteld"
    ],
    "planned": [
      "Adoption planned",
      "Blijvend gebruik gepland"
    ],
    "reported_adopting": [
      "Sustained use reported — not independently verified",
      "Blijvend gebruik gemeld — niet onafhankelijk geverifieerd"
    ],
    "limited": [
      "Limited use reported",
      "Beperkt gebruik gemeld"
    ],
    "not_adopting": [
      "No sustained use reported",
      "Geen blijvend gebruik gemeld"
    ]
  },
  "issue_state": {
    "unknown": [
      "Not established",
      "Nog niet vastgesteld"
    ],
    "not_observed": [
      "No issue reported as observed",
      "Geen probleem als waargenomen gemeld"
    ],
    "reported_open": [
      "Open issue reported",
      "Open probleem gemeld"
    ],
    "in_progress": [
      "Issue handling reported in progress",
      "Probleemafhandeling als in uitvoering gemeld"
    ],
    "reported_resolved": [
      "Resolution reported — not independently verified",
      "Oplossing gemeld — niet onafhankelijk geverifieerd"
    ],
    "disputed": [
      "Issue resolution or account disputed",
      "Probleemafhandeling of lezing betwist"
    ]
  },
  "renewal_state": {
    "unknown": [
      "Not established",
      "Nog niet vastgesteld"
    ],
    "planned": [
      "Renewal planned",
      "Verlenging gepland"
    ],
    "reported_requested": [
      "Renewal request reported",
      "Verlengingsverzoek gemeld"
    ],
    "reported_renewed": [
      "Renewal reported — not executed here",
      "Verlenging gemeld — hier niet uitgevoerd"
    ],
    "declined": [
      "Renewal reported declined",
      "Verlenging als afgewezen gemeld"
    ]
  },
  "offboarding_state": {
    "unknown": [
      "Not established",
      "Nog niet vastgesteld"
    ],
    "planned": [
      "Conclusion planned",
      "Afronding gepland"
    ],
    "requested": [
      "Conclusion requested",
      "Afronding aangevraagd"
    ],
    "in_progress": [
      "Conclusion reported in progress",
      "Afronding als in uitvoering gemeld"
    ],
    "reported_completed": [
      "Conclusion externally reported complete",
      "Afronding extern als voltooid gemeld"
    ],
    "cancelled": [
      "Conclusion reported cancelled",
      "Afronding als geannuleerd gemeld"
    ]
  },
  "privacy_state": {
    "unknown": [
      "Not established",
      "Nog niet vastgesteld"
    ],
    "not_requested": [
      "No data request reported",
      "Geen gegevensverzoek gemeld"
    ],
    "requested": [
      "Data handling requested",
      "Gegevensafhandeling aangevraagd"
    ],
    "planned": [
      "Data handling planned",
      "Gegevensafhandeling gepland"
    ],
    "in_progress": [
      "Data handling externally reported in progress",
      "Gegevensafhandeling extern als in uitvoering gemeld"
    ],
    "reported_completed": [
      "Data handling externally reported complete — no operation here",
      "Gegevensafhandeling extern als voltooid gemeld — hier geen uitvoering"
    ],
    "disputed": [
      "Data-request handling disputed",
      "Afhandeling van het gegevensverzoek betwist"
    ]
  },
  "privacy_request_kind": {
    "unknown": [
      "Not established",
      "Nog niet vastgesteld"
    ],
    "export": [
      "Export request",
      "Exportverzoek"
    ],
    "deletion": [
      "Deletion request",
      "Verwijderingsverzoek"
    ],
    "both": [
      "Export and deletion requests",
      "Export- en verwijderingsverzoek"
    ],
    "other": [
      "Other scoped request",
      "Ander afgebakend verzoek"
    ]
  }
}
export const CUSTOMER_SUCCESS_AUXILIARY = ['title', ...Object.keys(CUSTOMER_SUCCESS_LABELS).filter(key => !CUSTOMER_SUCCESS_TOPICS.includes(key))]
export const CUSTOMER_SUCCESS_ISSUES = {
  "customer_success_record_type_unknown": [
    "Specify whether this is a process, customer relationship or service case.",
    "Geef aan of dit een proces, klantrelatie of servicevraag betreft."
  ],
  "customer_success_process_state_unknown": [
    "Describe the reported stage of the repeatable process.",
    "Beschrijf de gemelde fase van het herhaalbare proces."
  ],
  "customer_success_record_scope_needs_review": [
    "Separate process plans from observations about a specific customer or service case.",
    "Scheid procesplannen van waarnemingen over een specifieke klant of servicevraag."
  ],
  "customer_success_process_paused": [
    "The process is reported paused; review its scope and handoffs.",
    "Het proces is als gepauzeerd gemeld; beoordeel afbakening en overdrachten."
  ],
  "customer_success_process_retired": [
    "The process is reported retired; no operation has been executed here.",
    "Het proces is als beëindigd gemeld; hier is geen handeling uitgevoerd."
  ],
  "customer_success_case_context_missing": [
    "Describe the service-case scope, impact and responsible responder.",
    "Beschrijf afbakening, impact en verantwoordelijke voor deze servicevraag."
  ],
  "customer_success_start_missing": [
    "Record the intended start date.",
    "Leg de beoogde startdatum vast."
  ],
  "customer_success_target_before_start": [
    "The target date predates the intended start; revisit the plan.",
    "De streefdatum ligt vóór de beoogde start; herzie het plan."
  ],
  "customer_success_target_review_due": [
    "The planned target date has been reached; review progress without inferring completion or breach.",
    "De geplande streefdatum is bereikt; beoordeel voortgang zonder afronding of tekortkoming aan te nemen."
  ],
  "customer_success_acceptance_context_missing": [
    "Describe whose acceptance, of what, against which criteria, and its reported role, scope and origin.",
    "Beschrijf wiens acceptatie, waarvan, aan welke criteria, en de gemelde rol, afbakening en herkomst."
  ],
  "customer_success_acceptance_unconfirmed": [
    "Acceptance details are present but its reported state is not established.",
    "Acceptatiegegevens zijn aanwezig maar de gemelde status is niet vastgesteld."
  ],
  "customer_success_acceptance_restricted": [
    "Acceptance restrictions are reported; review their exact scope.",
    "Acceptatiebeperkingen zijn gemeld; beoordeel de exacte afbakening."
  ],
  "customer_success_acceptance_withdrawn": [
    "Acceptance is reported withdrawn; activation and adoption remain separate reports.",
    "Acceptatie is als ingetrokken gemeld; activatie en blijvend gebruik blijven afzonderlijke meldingen."
  ],
  "customer_success_acceptance_expired": [
    "The reported acceptance end date has been reached.",
    "De gemelde einddatum van acceptatie is bereikt."
  ],
  "customer_success_acceptance_end_before_event": [
    "The acceptance end date cannot precede its reported acceptance date.",
    "De einddatum van acceptatie kan niet vóór de gemelde acceptatiedatum liggen."
  ],
  "customer_success_onboarding_context_missing": [
    "Describe implementation steps, entry and exit conditions, version scope and responsible handoffs.",
    "Beschrijf implementatiestappen, begin- en eindvoorwaarden, versieafbakening en verantwoordelijke overdrachten."
  ],
  "customer_success_activation_criteria_missing": [
    "Describe what would count as meaningful first use.",
    "Beschrijf wat als betekenisvol eerste gebruik zou tellen."
  ],
  "customer_success_adoption_criteria_missing": [
    "Describe what would count as sustained use.",
    "Beschrijf wat als blijvend gebruik zou tellen."
  ],
  "customer_success_service_context_missing": [
    "Describe service scope, target, observation period, method and responsible responder.",
    "Beschrijf serviceafbakening, doel, waarnemingsperiode, methode en verantwoordelijke."
  ],
  "customer_success_response_context_missing": [
    "Describe the issue’s impact, proposed response, responsible person and communication scope.",
    "Beschrijf impact, voorgestelde reactie, verantwoordelijke en communicatieafbakening van het probleem."
  ],
  "customer_success_health_context_missing": [
    "Describe assessment criteria, period, method, assumptions and limits; no score is calculated.",
    "Beschrijf beoordelingscriteria, periode, methode, aannames en beperkingen; er wordt geen score berekend."
  ],
  "customer_success_relationship_context_missing": [
    "Describe the relationship scope and intended service outcome.",
    "Beschrijf de relatieafbakening en het beoogde dienstverleningsresultaat."
  ],
  "customer_success_advocacy_context_missing": [
    "Describe recommendation or reference scope and the reported permission basis and origin.",
    "Beschrijf afbakening van aanbeveling of referentie en de gemelde toestemmingsbasis en herkomst."
  ],
  "customer_success_advocacy_permission_needs_review": [
    "Review permission separately; feedback or advocacy does not grant publication or contact rights.",
    "Beoordeel toestemming afzonderlijk; feedback of een aanbeveling verleent geen publicatie- of contactrechten."
  ],
  "customer_success_offboarding_context_missing": [
    "Describe the exact offboarding scope and responsible party.",
    "Beschrijf de exacte afrondingsafbakening en verantwoordelijke partij."
  ],
  "customer_success_privacy_context_missing": [
    "Describe the customer data-request scope, responsible party and reported basis.",
    "Beschrijf afbakening, verantwoordelijke partij en gemelde basis van het klantgegevensverzoek."
  ],
  "customer_success_privacy_kind_unknown": [
    "Identify the requested data operation; export and deletion are different requests.",
    "Benoem de gevraagde gegevenshandeling; export en verwijdering zijn verschillende verzoeken."
  ],
  "customer_success_privacy_state_unresolved": [
    "A data-handling observation is present while the reported handling state is unresolved.",
    "Een waarneming over gegevensafhandeling is aanwezig terwijl de gemelde afhandelingsstatus onduidelijk is."
  ],
  "customer_success_activation_blocked": [
    "Activation is reported blocked; review the condition without changing other states.",
    "Activatie is als geblokkeerd gemeld; beoordeel de omstandigheid zonder andere statussen te wijzigen."
  ],
  "customer_success_adoption_limited": [
    "Limited use is reported; review context and remaining needs.",
    "Beperkt gebruik is gemeld; beoordeel context en resterende behoeften."
  ],
  "customer_success_adoption_not_adopting": [
    "No sustained use is reported; review the observation and its limits.",
    "Geen blijvend gebruik is gemeld; beoordeel de waarneming en beperkingen."
  ],
  "customer_success_issue_reported_open": [
    "An open service issue is reported; no ticket or notification has been created.",
    "Een open serviceprobleem is gemeld; geen ticket of notificatie is aangemaakt."
  ],
  "customer_success_issue_in_progress": [
    "Issue handling is reported in progress; review its scope and evidence.",
    "Probleemafhandeling is als in uitvoering gemeld; beoordeel afbakening en onderbouwing."
  ],
  "customer_success_issue_disputed": [
    "The service issue or its handling is disputed.",
    "Het serviceprobleem of de afhandeling is betwist."
  ],
  "customer_success_renewal_declined": [
    "Renewal is reported declined; no account has been ended.",
    "Verlenging is als afgewezen gemeld; geen account is beëindigd."
  ],
  "customer_success_offboarding_requested": [
    "Offboarding is requested, not executed by this record.",
    "Afronding is aangevraagd, niet uitgevoerd door dit dossier."
  ],
  "customer_success_offboarding_in_progress": [
    "Offboarding is externally reported in progress.",
    "Afronding is extern als in uitvoering gemeld."
  ],
  "customer_success_offboarding_reported_completed": [
    "Offboarding is externally reported complete; this record changes no account.",
    "Afronding is extern als voltooid gemeld; dit dossier wijzigt geen account."
  ],
  "customer_success_offboarding_cancelled": [
    "Offboarding is reported cancelled; review the scoped report.",
    "Afronding is als geannuleerd gemeld; beoordeel de afgebakende melding."
  ],
  "customer_success_privacy_requested": [
    "A customer data operation is requested; no export or deletion is executed here.",
    "Een klantgegevenshandeling is aangevraagd; hier wordt geen export of verwijdering uitgevoerd."
  ],
  "customer_success_privacy_in_progress": [
    "Data handling is externally reported in progress; review the exact operation and scope.",
    "Gegevensafhandeling is extern als in uitvoering gemeld; beoordeel de exacte handeling en afbakening."
  ],
  "customer_success_privacy_reported_completed": [
    "Data handling is externally reported complete; this is not an export or deletion by Changepreneurship.",
    "Gegevensafhandeling is extern als voltooid gemeld; dit is geen export of verwijdering door Changepreneurship."
  ],
  "customer_success_privacy_disputed": [
    "The customer data-request handling is disputed.",
    "De afhandeling van het klantgegevensverzoek is betwist."
  ],
  "customer_success_observation_context_missing": [
    "Describe the observation date, measurement period, method and limits.",
    "Beschrijf waarnemingsdatum, meetperiode, methode en beperkingen."
  ],
  "customer_success_observation_finding_missing": [
    "Explain the interpretation and uncertainty behind the reported observations.",
    "Beschrijf interpretatie en onzekerheid achter de gemelde waarnemingen."
  ],
  "customer_success_observation_before_start": [
    "The observation predates the intended start; review timing and scope.",
    "De waarneming ligt vóór de beoogde start; beoordeel timing en afbakening."
  ],
  "customer_success_review_before_event": [
    "The review date cannot precede a reported customer event.",
    "De herbeoordelingsdatum kan niet vóór een gemelde klantgebeurtenis liggen."
  ],
  "customer_success_review_date_missing": [
    "Set a date for human review.",
    "Stel een datum voor menselijke herbeoordeling vast."
  ],
  "customer_success_review_due": [
    "The human review date has been reached; no action or state change was triggered.",
    "De datum voor menselijke herbeoordeling is bereikt; geen handeling of statuswijziging is gestart."
  ],
  "customer_success_observation_needs_evidence": [
    "Review the reported observations against this record’s own sources and their limits.",
    "Beoordeel gemelde waarnemingen aan de hand van de eigen bronnen en beperkingen van dit dossier."
  ],
  "customer_success_acceptance_needs_evidence": [
    "Review this record’s reported acceptance against its own sources.",
    "Beoordeel de gemelde acceptatie van dit dossier aan de hand van de eigen bronnen."
  ],
  "customer_success_advocacy_needs_evidence": [
    "Review the reported recommendation or reference against this record’s own sources.",
    "Beoordeel de gemelde aanbeveling of referentie aan de hand van de eigen bronnen van dit dossier."
  ],
  "customer_success_acceptance_observation_missing": [
    "Describe and date the reported acceptance; a plan is not a completed event.",
    "Beschrijf en dateer gemelde acceptatie; een plan is geen uitgevoerde gebeurtenis."
  ],
  "customer_success_acceptance_observation_future": [
    "A reported acceptance event cannot be dated in the future.",
    "Een gemelde gebeurtenis rond acceptatie kan niet in de toekomst worden gedateerd."
  ],
  "customer_success_activation_observation_missing": [
    "Describe and date the reported activation; a plan is not a completed event.",
    "Beschrijf en dateer gemelde activatie; een plan is geen uitgevoerde gebeurtenis."
  ],
  "customer_success_activation_observation_future": [
    "A reported activation event cannot be dated in the future.",
    "Een gemelde gebeurtenis rond activatie kan niet in de toekomst worden gedateerd."
  ],
  "customer_success_adoption_observation_missing": [
    "Describe and date the reported adoption; a plan is not a completed event.",
    "Beschrijf en dateer gemelde blijvend gebruik; een plan is geen uitgevoerde gebeurtenis."
  ],
  "customer_success_adoption_observation_future": [
    "A reported adoption event cannot be dated in the future.",
    "Een gemelde gebeurtenis rond blijvend gebruik kan niet in de toekomst worden gedateerd."
  ],
  "customer_success_issue_observation_missing": [
    "Describe and date the reported service issue; a plan is not a completed event.",
    "Beschrijf en dateer gemelde serviceprobleem; een plan is geen uitgevoerde gebeurtenis."
  ],
  "customer_success_issue_observation_future": [
    "A reported service issue event cannot be dated in the future.",
    "Een gemelde gebeurtenis rond serviceprobleem kan niet in de toekomst worden gedateerd."
  ],
  "customer_success_renewal_observation_missing": [
    "Describe and date the reported renewal; a plan is not a completed event.",
    "Beschrijf en dateer gemelde verlenging; een plan is geen uitgevoerde gebeurtenis."
  ],
  "customer_success_renewal_observation_future": [
    "A reported renewal event cannot be dated in the future.",
    "Een gemelde gebeurtenis rond verlenging kan niet in de toekomst worden gedateerd."
  ],
  "customer_success_offboarding_observation_missing": [
    "Describe and date the reported offboarding; a plan is not a completed event.",
    "Beschrijf en dateer gemelde afronding; een plan is geen uitgevoerde gebeurtenis."
  ],
  "customer_success_offboarding_observation_future": [
    "A reported offboarding event cannot be dated in the future.",
    "Een gemelde gebeurtenis rond afronding kan niet in de toekomst worden gedateerd."
  ],
  "customer_success_privacy_observation_missing": [
    "Describe and date the reported customer data handling; a plan is not a completed event.",
    "Beschrijf en dateer gemelde klantgegevensafhandeling; een plan is geen uitgevoerde gebeurtenis."
  ],
  "customer_success_privacy_observation_future": [
    "A reported customer data handling event cannot be dated in the future.",
    "Een gemelde gebeurtenis rond klantgegevensafhandeling kan niet in de toekomst worden gedateerd."
  ]
}
