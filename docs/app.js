/* Changepreneurship — Precision Venture OS Interactive Controller */
(() => {
  const LOCALE_KEY = 'cp_landing_locale';

  const COPY = {
    en: {
      pageTitle: 'Changepreneurship — Venture-building simplified',
      metaDescription:
        'Changepreneurship turns your raw idea into an evidence-backed venture. Explore the 8-stage guided path and run the 60-second venture stress-test.',
      skip: 'Skip to content',
      navigation: 'Main navigation',
      brand: 'Changepreneurship home',
      languageLabel: 'Switch language',
      readiness: 'Try the 60s stress-test',
      navJourney: '8 Stages',
      navStress: '60s Stress-test',
      navDeliverables: 'Deliverables',
      navFaq: 'FAQ',
      navCta: 'Run check',
      heroBadge: 'Venture OS · Step 0 → Phase 7',
      heroTitleMain: 'Turn an idea into an',
      heroTitleAccent: 'evidence-backed venture.',
      heroLead:
        'Changepreneurship is built so AI executes the heavy lifting — synthesizing research, drafting plans, connecting venture facts across stages, and modeling numbers — while keeping you in charge of top-level direction because the business is built for you.',
      heroHonesty:
        'If something lacks evidence, AI flags it as an assumption and queues what to verify—before you spend time or budget.',
      heroCtaPrimary: 'Try the 60s stress-test',
      heroCtaSecondary: 'Explore the 8 stages',
      trust: ['AI executes · You steer', 'Step 0–7 guided path', 'EN / NL bilingual'],
      graphTitle: 'Live Venture Graph',
      graphHint: 'Click a node or simulate a shift',
      simAria: 'Simulate a change',
      simLabels: {
        baseline: 'Baseline',
        segment: 'Shift target segment',
        runway: 'Runway drops < 3m',
      },
      statusSynced: 'Synced',
      statusReview: 'Needs review',
      nodes: {
        founder: {
          name: 'Founder Fit',
          sub: 'Runway, hours & skill edge',
          tag: 'STEP 0 · FOUNDER FIT',
          links: '→ Offer · Economics',
          text: 'Anchors weekly hours, cash runway, and domain strengths before your plan assumes resources you do not have.',
        },
        customer: {
          name: 'Customer',
          sub: 'Urgency & interview proof',
          tag: 'PHASE 3 · CUSTOMER PROOF',
          links: '→ Offer · Next Step',
          text: 'Separates direct interview signals from broad target guesses so you never build for "everyone".',
        },
        offer: {
          name: 'Offer',
          sub: 'Value proposition & scope',
          tag: 'PHASE 2 · OFFER & SCOPE',
          links: '← Founder Fit · Customer → Economics · Next Step',
          text: 'Your offer connects a verified buyer need to realistic unit economics before you write production code.',
        },
        economics: {
          name: 'Economics',
          sub: 'Pricing, CAC & burn cap',
          tag: 'PHASE 4 · UNIT ECONOMICS',
          links: '← Founder Fit · Offer → Viability',
          text: 'Translates pricing assumptions and build caps into a concrete break-even and runway check.',
        },
        next: {
          name: 'Next Step',
          sub: 'Lowest-cost proof test',
          tag: 'ACTION · NEXT PROOF TEST',
          links: '← Customer · Offer',
          text: 'Queues the single smallest real-world test that retires your highest risk this week.',
        },
      },
      simReadouts: {
        segment: {
          tag: 'RIPPLE ACTIVE · SEGMENT SHIFT',
          links: 'Customer ➔ Offer · Economics · Next Step',
          text: 'AI automatically redrafts Offer positioning, pricing assumptions, and interview questions, then asks for your top-level sign-off on the new buyer segment.',
        },
        runway: {
          tag: 'RIPPLE ACTIVE · RUNWAY GUARD',
          links: 'Founder Fit ➔ Economics · Next Step',
          text: 'AI recalculates burn ceilings, strips speculative tech build steps, and drafts a zero-code pre-sell experiment—waiting for you to approve the leaner direction.',
        },
      },
      journeyEyebrow: 'Guided venture architecture',
      journeyTitle: 'From Founder Readiness (Step 0) to Real-World Launch.',
      journeyLead:
        'AI drafts and connects the work across every stage; you set top-level direction and personal boundaries before downstream plans unlock.',
      stagePrev: 'Previous stage',
      stageNext: 'Next stage',
      stageRailAria: 'Venture stages',
      gateLabel: 'Evidence gate',
      aiExecLabel: 'AI executes',
      youDirectLabel: 'Your top-level direction',
      feedsLabel: 'Feeds into:',
      workspacePreviewTag: 'WORKSPACE SNAPSHOT',
      stages: [
        {
          pill: 'Founder Fit',
          badge: 'STEP 0 · PERSONAL BASELINE',
          title: 'Assess whether you can sustain the venture right now.',
          desc: 'Before evaluating a business idea, map your cash runway, weekly focus hours, risk tolerance, and execution habits.',
          aiExec: 'Builds your personal operating constraints, safe burn ceiling, and tailored pacing limits across all 7 phases.',
          youDirect: 'Confirm how many hours/week and how much cash buffer you are truly willing to risk.',
          gate: 'Minimum 5 hrs/wk commitment + honest buffer visibility before unlocking build steps.',
          feeds: ['P1 Starting Point', 'P4 Financial Plan', 'Step 7 Launch Guard'],
          metric: '4.2 mo runway · 15 hrs/wk',
          caption: 'Founder operating profile calibrated',
          checks: ['Runway threshold checked', 'Weekly focus hours locked', 'Burn ceiling set at €500'],
        },
        {
          pill: 'Starting Point',
          badge: 'PHASE 1 · ORIENTATION',
          title: 'Clarify your real problem, constraints, and starting posture.',
          desc: 'Use the AI-guided Answer Coach to sharpen vague thoughts into a concrete problem hypothesis with explicit falsification criteria.',
          aiExec: 'Transforms rough notes into a structured venture brief, domain screening, and cross-stage knowledge graph.',
          youDirect: 'Choose the overarching vision, mission problem worth solving, and non-negotiable direction.',
          gate: 'Clear problem articulation + non-generic buyer definition.',
          feeds: ['P2 Idea Scope', 'P3 Interview Script', 'CKPG Venture Graph'],
          metric: '13/13 Intake Questions',
          caption: 'Starter brief & kill criteria drafted',
          checks: ['Answer Coach clarity pass', 'Regulated sector screening', 'Baseline risks logged'],
        },
        {
          pill: 'Your Idea',
          badge: 'PHASE 2 · CONCEPT EXPLORATION',
          title: 'Explore solution shapes without locking into software too early.',
          desc: 'Compare service-first, concierge, and product approaches against buyer urgency and your actual capacity.',
          aiExec: 'Drafts solution alternatives, scopes Lean vs. Full builds, and maps operational trade-offs.',
          youDirect: 'Pick the strategic vehicle (service, SaaS, or hybrid) you actually want to own and run.',
          gate: 'Distinct value proposition tied to measurable hours or euros saved.',
          feeds: ['P3 Problem Validation', 'P5 Concept Spec'],
          metric: '3 Solution Paths Scored',
          caption: 'Lowest-friction path prioritized',
          checks: ['Problem-solution hypotheses listed', 'Build complexity scored', 'Scope bloat flagged early'],
        },
        {
          pill: 'Your Market',
          badge: 'PHASE 3 · CUSTOMER PROOF',
          title: 'Separate direct customer evidence from founder guesswork.',
          desc: 'Log buyer interviews, survey scores, and willingness-to-pay notes. Unproven claims remain visibly tagged as assumptions.',
          aiExec: 'Generates tailored interview scripts, extracts themes from transcripts, and flags unproven assumptions.',
          youDirect: 'Hold real buyer conversations and decide which segment and pain level justifies committing.',
          gate: 'At least 3–5 direct buyer interviews confirming pain urgency >= 4/5.',
          feeds: ['P4 Revenue Model', 'P5 Positioning', 'Deliverable Share Gate'],
          metric: '4 Direct Interviews · 9/12 Pain',
          caption: 'PROCEED_WITH_CONDITIONS verdict',
          checks: ['Buyer urgency verified', 'Competing workaround mapped', 'Pricing sensitivity noted'],
        },
        {
          pill: 'Business Pillars',
          badge: 'PHASE 4 · OPERATING MODEL',
          title: 'Connect legal structure, revenue mechanics, and burn limits.',
          desc: 'Model pricing tiers, BV/sole-prop trade-offs, co-founder equity splits, and break-even timelines in one connected view.',
          aiExec: 'Computes 24-month cashflow scenarios, unit economics formulas, equity splits, and compliance checklists.',
          youDirect: 'Approve your pricing posture, ownership/equity boundaries, and preferred legal risk appetite.',
          gate: 'Positive unit economics hypothesis + clear legal/compliance checklist.',
          feeds: ['P6 Business Growth', 'Formation Blueprint'],
          metric: '€149/mo · 3.8x LTV/CAC target',
          caption: 'Unit economics & entity model synced',
          checks: ['Revenue & margin formula verified', 'Co-founder vesting modeled', 'GDPR / sector compliance listed'],
        },
        {
          pill: 'Concept',
          badge: 'PHASE 5 · OFFER ARCHITECTURE',
          title: 'Turn validated findings into a crystal-clear market offer.',
          desc: 'Package deliverables, onboarding promises, and proof points into a concise offer pitch backed by Phase 3 quotes.',
          aiExec: 'Assembles investor- and buyer-ready offer decks, proof summaries, and objection responses automatically.',
          youDirect: 'Sign off on core customer promises and which verified proof points go public.',
          gate: 'Zero unsupported claims allowed in external pitch exports.',
          feeds: ['P7 Prototype Spec', 'Venture Verdict PDF'],
          metric: '100% Claim Traceability',
          caption: 'Every claim linked to interview proof',
          checks: ['Core promise backed by interviews', 'Objection handling prepared', 'Share-link watermark configured'],
        },
        {
          pill: 'Growth',
          badge: 'PHASE 6 · ACQUISITION ENGINE',
          title: 'Pick one repeatable channel that fits your weekly hours.',
          desc: 'Rank outbound, warm network, partnerships, and content channels by payback speed and solo-founder feasibility.',
          aiExec: 'Scores acquisition channels against your hours/runway and drafts outreach sequences and playbooks.',
          youDirect: 'Choose the go-to-market channel and weekly cadence that matches your strengths.',
          gate: '1 primary channel + weekly outreach cadence defined.',
          feeds: ['P7 Pilot Pipeline'],
          metric: 'Channel Fit: Direct Warm Outbound',
          caption: '15 target accounts queued',
          checks: ['Time-per-lead estimated', 'First 10 buyers listed', 'Conversion checkpoints set'],
        },
        {
          pill: 'Real-World Test',
          badge: 'PHASE 7 · PILOT LAUNCH GATE',
          title: 'Validate real commitments (LOIs or paid pilots) before scaling.',
          desc: 'Run a bounded pilot experiment, collect real transaction signals, and trigger reactive graph updates if reality differs.',
          aiExec: 'Tracks pilot metrics, detects downstream graph drift, and drafts next-iteration adjustments automatically.',
          youDirect: 'Make the final go, pivot, or stop call because the live venture is built for you.',
          gate: 'Paid pilot / LOI confirmed before scaling spend or hiring.',
          feeds: ['Live Venture Ledger', 'Post-Journey Roadmap'],
          metric: 'Pilot Goal: 2 Paid Teams',
          caption: 'Pre-scale safety gate active',
          checks: ['Pilot success threshold locked', 'Stale ripple alerts enabled', 'Go / pivot decision logged'],
        },
      ],
      stressBadge: '60-second stress-test · zero AI credits',
      stressTitle: 'Diagnose your biggest startup risk before you build.',
      stressLead:
        'Test a preset scenario in one click or enter your own context. See what AI immediately prepares for your venture and which top-level direction decision stays with you.',
      presetLabel: 'Try preset:',
      presets: {
        regulated: 'Healthtech (Regulated)',
        sidehustle: 'Side-Hustle',
        early: 'Early Idea',
      },
      labelStartingPoint: 'Current starting point',
      labelEvidence: 'Evidence gathered so far',
      labelProblem: 'What concrete problem are you solving?',
      labelWho: 'Who experiences this problem most urgently?',
      labelRunway: 'Personal cash runway',
      labelTime: 'Weekly founder capacity',
      placeholderProblem: 'e.g. Independent clinics lose 6 hours/week reconciling claims',
      placeholderWho: 'e.g. Clinic managers with 3–15 staff in Europe',
      submitStress: 'Run 60-second venture snapshot',
      stressErrorMissing: 'Briefly describe the problem you solve and who experiences it.',
      stressIdleTitle: 'AI execution engine — steered by your top-level direction.',
      stressIdleDesc:
        'Click any preset above or enter your context on the left. See what AI immediately prepares for you and which strategic call stays in your hands.',
      stressIdleBullets: [
        'AI drafts plans, models numbers, and prepares validation packs automatically.',
        'You stay in the loop for top-level direction, domain boundaries, and external approvals.',
      ],
      copyDiagnostic: 'Copy diagnostic',
      copiedDiagnostic: 'Copied!',
      spOptions: {
        vague_idea: 'Early / vague idea',
        clear_idea: 'Clear concept',
        side_hustle: 'Side-hustle alongside job',
        regulated_high_risk: 'Regulated (healthtech / fintech)',
      },
      evOptions: {
        none: 'No evidence yet (assumptions only)',
        personalExperience: 'Personal experience',
        customerConversations: '3+ customer interviews done',
        validated: 'Paid pilot or LOI secured',
      },
      rwOptions: {
        none: 'No cash buffer calculated',
        underThreeMonths: 'Under 3 months runway',
        threeToSixMonths: '3–6 months runway',
        sixPlusMonths: '6+ months runway',
      },
      tmOptions: {
        underFiveHours: 'Under 5 hours / week',
        fiveToFifteenHours: '5–15 hours / week',
        fifteenPlusHours: '15+ hours / week',
      },
      delivEyebrow: 'Sample deliverables',
      delivTitle: 'See the exact venture documents you walk away with.',
      delivLead:
        'Switch documents and toggle the evidence lens to see how verified customer facts stay separated from unproven assumptions.',
      delivAria: 'Sample categories',
      tabLabels: {
        readiness: 'Founder Readiness',
        verdict: 'Market Verdict',
        blueprint: 'Formation Blueprint',
      },
      lensAria: 'Evidence lens filter',
      lens: {
        all: 'All',
        verified: 'Verified Evidence',
        assumption: 'Open Assumptions',
      },
      proofTagVerified: 'Verified',
      proofTagAssumption: 'Assumption',
      faqTitle: 'A few',
      faqTitleAccent: 'good questions.',
      faqLead: 'Clear answers, even before you begin.',
      questions: [
        {
          title: 'Do I need a fully developed idea?',
          answer:
            'No. You can begin with your ambitions, resources and an initial direction. You will develop your idea step by step.',
        },
        {
          title: 'Does AI do all the work for me?',
          answer:
            'Yes — that is our intent. Changepreneurship is built so AI does the heavy lifting: structuring research, drafting plans, connecting venture data across stages, modeling numbers, and preparing next steps. We keep you in the loop for top-level direction and key approvals, because the business is built for you and must match your goals, boundaries, and real-world decisions.',
        },
        {
          title: 'What does it cost?',
          answer:
            'Core features are not tied to a subscription. Optional AI insights use prepaid credits: actual attributable provider-token cost × 2.5, with no minimum charge per workflow. Before paid insights run, review the estimate and maximum debit and give explicit approval. Model rates can change; check the current quote and terms in the app.',
        },
        {
          title: 'What if my idea is not ready yet?',
          answer:
            'Moving forward is not always the right next step. If evidence is missing or conflicting, Changepreneurship helps you see what needs attention. Revising, researching further or pausing are all part of venture-building.',
        },
      ],
      closingAria: 'Start your check',
      closingTitle: 'You do not need to know everything.',
      closingAccent: 'Just where you want to begin.',
      closingLead:
        'Run the 60-second venture stress-test to surface your #1 risk before writing a single line of code.',
      closingCta: 'Run your 60-second check',
      disclaimer: 'Support for venture-building. No guarantee of success.',
    },
    nl: {
      pageTitle: 'Changepreneurship — Venture-building simplified',
      metaDescription:
        'Changepreneurship zet een pril idee om in een onderbouwde venture. Verken de 8 begeleide fasen en doe de 60-seconden stresstest.',
      skip: 'Naar de inhoud',
      navigation: 'Hoofdnavigatie',
      brand: 'Changepreneurship startpagina',
      languageLabel: 'Taal wijzigen',
      readiness: 'Doe de 60s stresstest',
      navJourney: '8 Fasen',
      navStress: '60s Stresstest',
      navDeliverables: 'Resultaten',
      navFaq: 'Veelgestelde vragen',
      navCta: 'Start check',
      heroBadge: 'Venture OS · Stap 0 → Fase 7',
      heroTitleMain: 'Zet een idee om in een',
      heroTitleAccent: 'onderbouwde venture.',
      heroLead:
        'Changepreneurship is gebouwd zodat AI het zware werk uitvoert — onderzoek structureren, plannen uitwerken, venture-feiten over alle fasen verbinden en cijfers doorrekenen — terwijl jij de koers op hoofdlijnen bepaalt omdat het bedrijf voor jou wordt gebouwd.',
      heroHonesty:
        'Ontbreekt er bewijs? Dan markeert AI dat als aanname en zet direct klaar wat eerst getoetst moet worden—voordat je tijd of budget vastlegt.',
      heroCtaPrimary: 'Doe de 60s stresstest',
      heroCtaSecondary: 'Bekijk de 8 fasen',
      trust: ['AI voert uit · Jij stuurt', 'Stap 0–7 begeleid pad', 'EN / NL tweetalig'],
      graphTitle: 'Live Venture-Graaf',
      graphHint: 'Klik op een knooppunt of simuleer een wijziging',
      simAria: 'Simuleer een wijziging',
      simLabels: {
        baseline: 'Basismodel',
        segment: 'Doelgroep wijzigen',
        runway: 'Runway daalt < 3m',
      },
      statusSynced: 'Synchroon',
      statusReview: 'Check nodig',
      nodes: {
        founder: {
          name: 'Founder Fit',
          sub: 'Runway, uren & kracht',
          tag: 'STAP 0 · FOUNDER FIT',
          links: '→ Aanbod · Economie',
          text: 'Brengt weekuren, financiële buffer en sterke punten in kaart voordat je plan te veel veronderstelt.',
        },
        customer: {
          name: 'Klant',
          sub: 'Urgentie & interviewbewijs',
          tag: 'FASE 3 · KLANTBEWIJS',
          links: '→ Aanbod · Volgende stap',
          text: 'Scheidt directe klantgesprekken van vage aannames zodat je nooit bouwt voor "iedereen".',
        },
        offer: {
          name: 'Aanbod',
          sub: 'Waardepropositie & scope',
          tag: 'FASE 2 · AANBOD & SCOPE',
          links: '← Founder Fit · Klant → Economie · Volgende stap',
          text: 'Verbindt een bewezen klantbehoefte met haalbare unit economics voordat je gaat bouwen.',
        },
        economics: {
          name: 'Economie',
          sub: 'Prijs, CAC & bestedingslimiet',
          tag: 'FASE 4 · UNIT ECONOMICS',
          links: '← Founder Fit · Aanbod → Houdbaarheid',
          text: 'Vertaalt prijsaannames en maximale bouwkosten naar een concrete break-even en runway-check.',
        },
        next: {
          name: 'Volgende stap',
          sub: 'Kleinste bewijstest',
          tag: 'ACTIE · EERSTVOLGENDE TEST',
          links: '← Klant · Aanbod',
          text: 'Zet de kleinste praktijkproef klaar om deze week je grootste risico weg te nemen.',
        },
      },
      simReadouts: {
        segment: {
          tag: 'IMPACTRIPLING · DOELGROEP GEWIJZIGD',
          links: 'Klant ➔ Aanbod · Economie · Volgende stap',
          text: 'AI herschrijft automatisch de positionering van het Aanbod, prijsaannames en interviewvragen, en vraagt jouw goedkeuring op hoofdlijnen voor het nieuwe klantsegment.',
        },
        runway: {
          tag: 'IMPACTRIPLING · RUNWAY-LIMIET',
          links: 'Founder Fit ➔ Economie · Volgende stap',
          text: 'AI berekent opnieuw het kostenplafond, schrapt speculatieve codebouw en zet een no-code voorverkooptest klaar—wachtend op jouw akkoord voor deze strakkere koers.',
        },
      },
      journeyEyebrow: 'Begeleide venture-architectuur',
      journeyTitle: 'Van Founder Readiness (Stap 0) tot Praktijktest.',
      journeyLead:
        'AI werkt de plannen en dwarsverbanden in elke fase uit; jij bepaalt de koers op hoofdlijnen en bewaakt je grenzen voordat vervolgstappen vrijkomen.',
      stagePrev: 'Vorige fase',
      stageNext: 'Volgende fase',
      stageRailAria: 'Venture-fasen',
      gateLabel: 'Bewijspoort',
      aiExecLabel: 'AI voert uit',
      youDirectLabel: 'Jouw koers op hoofdlijnen',
      feedsLabel: 'Voedt door naar:',
      workspacePreviewTag: 'WERKRUIMTE PREVIEW',
      stages: [
        {
          pill: 'Founder Fit',
          badge: 'STAP 0 · PERSOONLIJKE BASIS',
          title: 'Toets of ondernemen nu past bij jouw ruimte en draagkracht.',
          desc: 'Breng eerst je financiële buffer, beschikbare weekuren, risicoprofiel en executiegewoonten scherp in beeld.',
          aiExec: 'Stelt automatisch je persoonlijke randvoorwaarden, veilige kostenlimiet en tempo-grenzen in over alle 7 fasen.',
          youDirect: 'Bepaal hoeveel uur per week en welke financiële buffer je daadwerkelijk wilt inzetten.',
          gate: 'Minimaal 5 uur/week + eerlijk zicht op runway voordat bouwacties starten.',
          feeds: ['F1 Startpunt', 'F4 Financieel Plan', 'Stap 7 Livegang'],
          metric: '4,2 mnd runway · 15 u/wk',
          caption: 'Founder-profiel gekalibreerd',
          checks: ['Runway-drempel getoetst', 'Weekfocus vastgelegd', 'Bestedingslimiet op €500'],
        },
        {
          pill: 'Startpunt',
          badge: 'FASE 1 · ORIËNTATIE',
          title: 'Maak probleem, randvoorwaarden en richting vlijmscherp.',
          desc: 'Gebruik de AI-Antwoordcoach om vage gedachten om te zetten naar een concreet probleem met heldere weerleggingscriteria.',
          aiExec: 'Zet ruwe aantekeningen om in een compleet startdossier, domeinscreening en verbonden venture-graaf.',
          youDirect: 'Kies de overkoepelende visie, het probleem dat je wilt oplossen en de gewenste richting.',
          gate: 'Scherpe probleemstelling + afgebakende kopersgroep.',
          feeds: ['F2 Idee-scope', 'F3 Interviewscript', 'CKPG Venture-Graaf'],
          metric: '13/13 Intakevragen',
          caption: 'Startdossier & kill-criteria klaar',
          checks: ['Antwoordcoach-check voltooid', 'Regulatoire screening gedaan', 'Startrisico’s vastgelegd'],
        },
        {
          pill: 'Jouw Idee',
          badge: 'FASE 2 · CONCEPTVERKENNING',
          title: 'Verken oplossingen zonder te vroeg software te bouwen.',
          desc: 'Vergelijk dienstverlening, concierge-aanpak en productvormen op klanturgentie en jouw uitvoerbaarheid.',
          aiExec: 'Werkt oplossingsrichtingen uit, vergelijkt Lean vs. Full build en rekent uitvoeringslasten door.',
          youDirect: 'Kies welk type bedrijf (dienst, SaaS of hybride) past bij wat jij wilt opbouwen.',
          gate: 'Heldere waardepropositie gekoppeld aan meetbare besparing.',
          feeds: ['F3 Probleemvalidatie', 'F5 Conceptontwerp'],
          metric: '3 Oplossingsrichtingen',
          caption: 'Laagdrempeligste route gekozen',
          checks: ['Hypothesen uitgeschreven', 'Bouwcomplexiteit gewogen', 'Scope-risico gesignaleerd'],
        },
        {
          pill: 'Jouw Markt',
          badge: 'FASE 3 · KLANTBEWIJS',
          title: 'Scheid directe klantgesprekken van eigen aannames.',
          desc: 'Leg interviews, pijnscores en betalingsbereidheid vast. Onbewezen claims blijven zichtbaar als hypothese.',
          aiExec: 'Maakt interviewscripts op maat, haalt inzichten uit gespreksverslagen en markeert open aannames.',
          youDirect: 'Voer de gesprekken of keur goed welk klantsegment voldoende pijn heeft om op te focussen.',
          gate: 'Minimaal 3–5 directe gesprekken met pijnscore ≥ 4/5.',
          feeds: ['F4 Verdienmodel', 'F5 Positionering', 'Deellink-poort'],
          metric: '4 Directe Interviews · 9/12 Pijn',
          caption: 'Oordeel: PROCEED_WITH_CONDITIONS',
          checks: ['Klanturgentie bevestigd', 'Huidig alternatief in kaart', 'Prijsgevoeligheid genoteerd'],
        },
        {
          pill: 'Business Pijlers',
          badge: 'FASE 4 · BEDRIJFSMODEL',
          title: 'Verbind rechtsvorm, verdienmodel en cashflow-limieten.',
          desc: 'Bereken prijsmodellen, BV vs. eenmanszaak/VOF, aandeelhoudersverdeling en break-even in één samenhangend overzicht.',
          aiExec: 'Rekent 24-maands cashflow, unit economics, vestingschema’s en compliance-checklists volledig voor je uit.',
          youDirect: 'Geef akkoord op prijsstrategie, eigendomsverdeling en gewenste juridische risico-afdekking.',
          gate: 'Rekenkundig haalbare unit economics + compliance-checklist.',
          feeds: ['F6 Groeiplan', 'Rechtsvorm-blauwdruk'],
          metric: '€149/mnd · 3,8x LTV/CAC doel',
          caption: 'Verdienmodel & rechtsvorm synchroon',
          checks: ['Marge- en omzetformule gecheckt', 'Vestingschema doorgerekend', 'AVG / sectorregels opgenomen'],
        },
        {
          pill: 'Concept',
          badge: 'FASE 5 · AANBODARCHITECTUUR',
          title: 'Vertaal bewezen inzichten naar een onweerstaanbaar aanbod.',
          desc: 'Verpak beloften, opleveringen en bewijs in een scherp voorstel op basis van echte klantcitaten uit Fase 3.',
          aiExec: 'Stelt automatisch klantvoorstellen, bewijsdossiers en bezwaar-antwoorden samen uit alle verzamelde feiten.',
          youDirect: 'Bevestig de kernbelofte aan klanten en welke claims publiek gedeeld mogen worden.',
          gate: 'Geen ongeverifieerde claims in externe documenten.',
          feeds: ['F7 Prototype-spec', 'Marktoordeel PDF'],
          metric: '100% Claim-traceerbaarheid',
          caption: 'Elke belofte gekoppeld aan bewijs',
          checks: ['Kernbelofte onderbouwd', 'Bezwaren uit interviews verwerkt', 'Watermerk voor export ingesteld'],
        },
        {
          pill: 'Groei',
          badge: 'FASE 6 · KLANTACQUISITIE',
          title: 'Kies één herhaalbaar kanaal dat past bij jouw weekuren.',
          desc: 'Rangschik directe benadering, warm netwerk, partners en content op terugverdientijd en haalbaarheid.',
          aiExec: 'Vergelijkt groeikanalen op jouw beschikbare uren en schrijft kant-en-klare outreach- en partnerdraaiboeken.',
          youDirect: 'Kies het primaire groeikanaal en wekelijkse tempo dat bij jou past.',
          gate: '1 primair acquisitiekanaal + wekelijks ritme bepaald.',
          feeds: ['F7 Pilot-pijplijn'],
          metric: 'Kanaalfit: Directe Outreach',
          caption: '15 doeldossiers geselecteerd',
          checks: ['Tijd per lead begroot', 'Eerste 10 klanten benoemd', 'Conversiestappen vastgelegd'],
        },
        {
          pill: 'Praktijktest',
          badge: 'FASE 7 · PILOT & LIVEGANG',
          title: 'Valideer echte toezeggingen (LOI of betaalde pilot) vóór opschaling.',
          desc: 'Draai een begrensd experiment in de markt, meet echte betalingen en zie direct welke aannames bijgesteld moeten worden.',
          aiExec: 'Monitort pilotresultaten, signaleert impact op het plan en zet direct bijgestelde actievoorstellen klaar.',
          youDirect: 'Neem het uiteindelijke go-, bijstuur- of stopbesluit omdat de onderneming voor jou gebouwd wordt.',
          gate: 'Betaalde pilot of LOI binnen voordat kosten worden opgeschaald.',
          feeds: ['Live Bewijsdossier', 'Vervolgroadmap'],
          metric: 'Pilotdoel: 2 Betalende Teams',
          caption: 'Veiligheidspoort actief',
          checks: ['Slagingscriteria pilot vast', 'Impactmeldingen ingeschakeld', 'Go / bijsturen vastgelegd'],
        },
      ],
      stressBadge: '60-seconden stresstest · 0 AI-credits',
      stressTitle: 'Test eerst je grootste opstartrisico voordat je bouwt.',
      stressLead:
        'Kies een voorbeeldscenario of vul je eigen context in. Zie direct welk werk AI meteen voorbereidt en welke beslissing op hoofdlijnen bij jou blijft.',
      presetLabel: 'Voorbeeld:',
      presets: {
        regulated: 'Zorg / Medtech (Gereguleerd)',
        sidehustle: 'Side-Hustle',
        early: 'Pril Idee',
      },
      labelStartingPoint: 'Huidig vertrekpunt',
      labelEvidence: 'Bewijs tot nu toe',
      labelProblem: 'Welk concreet probleem los je op?',
      labelWho: 'Wie ervaart dit probleem het hardst?',
      labelRunway: 'Persoonlijke runway',
      labelTime: 'Beschikbare uren / week',
      placeholderProblem: 'Bijv. Huisartsen verliezen 6 uur/week aan handmatige declaraties',
      placeholderWho: 'Bijv. Praktijkmanagers bij tandarts- en huisartsenpraktijken (NL)',
      submitStress: 'Bereken mijn 60-seconden snapshot',
      stressErrorMissing: 'Beschrijf kort welk probleem je oplost en voor wie.',
      stressIdleTitle: 'AI-uitvoeringsengine — gestuurd op jouw koers op hoofdlijnen.',
      stressIdleDesc:
        'Klik op een voorbeeld hierboven of vul links je context in. Zie wat AI direct voorbereidt en welke richtinggevende keuze bij jou blijft.',
      stressIdleBullets: [
        'AI schrijft plannen, rekent modellen door en zet validatiepakketten voor je klaar.',
        'Jij houdt de regie op hoofdlijnen, persoonlijke grenzen en definitieve goedkeuringen.',
      ],
      copyDiagnostic: 'Kopieer analyse',
      copiedDiagnostic: 'Gekopieerd!',
      spOptions: {
        vague_idea: 'Pril / vaag idee',
        clear_idea: 'Concreet idee',
        side_hustle: 'Side-hustle naast werk',
        regulated_high_risk: 'Zorg, fintech of gereguleerd',
      },
      evOptions: {
        none: 'Nog geen bewijs (alleen aannames)',
        personalExperience: 'Eigen ervaring',
        customerConversations: '3+ klantgesprekken gevoerd',
        validated: 'Betalende pilot / LOI aanwezig',
      },
      rwOptions: {
        none: 'Nog geen buffer berekend',
        underThreeMonths: 'Minder dan 3 maanden buffer',
        threeToSixMonths: '3–6 maanden buffer',
        sixPlusMonths: '6+ maanden financiële ruimte',
      },
      tmOptions: {
        underFiveHours: 'Minder dan 5 uur per week',
        fiveToFifteenHours: '5–15 uur per week',
        fifteenPlusHours: '15+ uur per week',
      },
      delivEyebrow: 'Voorbeeldresultaten',
      delivTitle: 'Wat je concreet in handen krijgt.',
      delivLead:
        'Wissel tussen documenten en filter op bewijslens om te zien hoe feiten en open aannames scherp gescheiden blijven.',
      delivAria: 'Voorbeeldcategorieën',
      tabLabels: {
        readiness: 'Founder Readiness',
        verdict: 'Marktoordeel',
        blueprint: 'Rechtsvorm & Equity',
      },
      lensAria: 'Bewijsfilter',
      lens: {
        all: 'Alles',
        verified: 'Bewezen feiten',
        assumption: 'Open aannames',
      },
      proofTagVerified: 'Bewezen',
      proofTagAssumption: 'Aanname',
      faqTitle: 'Een paar',
      faqTitleAccent: 'goede vragen.',
      faqLead: 'Duidelijkheid, ook voordat je begint.',
      questions: [
        {
          title: 'Moet ik al een uitgewerkt idee hebben?',
          answer:
            'Nee. Je kunt beginnen bij je ambities, mogelijkheden en een eerste richting. Je werkt je idee stap voor stap verder uit.',
        },
        {
          title: 'Doet AI al het werk voor mij?',
          answer:
            'Ja — dat is precies de bedoeling. Changepreneurship is ontworpen zodat AI het zware werk uitvoert: onderzoek structureren, plannen uitwerken, je venture-data over alle fasen verbinden, cijfers doorrekenen en volgende stappen voorbereiden. We houden jou erbij voor de koers op hoofdlijnen en belangrijke keuzes, omdat het bedrijf voor jou wordt gebouwd en moet passen bij jouw doelen en grenzen.',
        },
        {
          title: 'Wat kost het gebruik?',
          answer:
            'De kernfuncties zijn niet gekoppeld aan een abonnement. Optionele AI-inzichten gebruiken prepaid credits: de werkelijke toerekenbare tokenkosten van de provider × 2,5, zonder minimumbedrag per workflow. Bekijk vooraf de raming en maximale afschrijving en geef expliciet toestemming voordat betaalde AI-inzichten starten. Modeltarieven kunnen wijzigen; controleer de actuele prijsopgave en voorwaarden in de app.',
        },
        {
          title: 'Wat als mijn idee nog niet klaar is?',
          answer:
            'Verdergaan is niet altijd de beste volgende stap. Ontbreekt er bewijs of zijn er tegenstrijdigheden, dan helpt Changepreneurship je te zien wat aandacht nodig heeft. Bijstellen, extra onderzoek doen of pauzeren hoort ook bij venture-building.',
        },
      ],
      closingAria: 'Start jouw check',
      closingTitle: 'Je hoeft nog niet alles te weten.',
      closingAccent: 'Alleen waar je wilt beginnen.',
      closingLead:
        'Doe de 60-seconden stresstest en ontdek jouw grootste opstartrisico voordat je begint met bouwen.',
      closingCta: 'Doe de 60-seconden check',
      disclaimer: 'Ondersteuning bij ondernemen. Geen garantie op succes.',
    },
  };

  const SAMPLES = {
    readiness: {
      badge: 'PHASE 1 · EVIDENCE GATE',
      titleEn: 'CareSync Intake — Readiness & Runway Gate',
      titleNl: 'CareSync Intake — Gereedheid & Runway Poort',
      metrics: [
        { labelEn: 'Financial Runway', labelNl: 'Financiële Runway', value: '4.2 months (Above 3m threshold)', kind: 'verified' },
        { labelEn: 'Weekly Focus', labelNl: 'Wekelijkse Focus', value: '18 hrs/wk alongside part-time role', kind: 'verified' },
        { labelEn: 'Recommended Posture', labelNl: 'Aanbevolen Houding', value: 'Conditional Go — Stabilize pilot cash', kind: 'assumption' },
      ],
      notes: [
        {
          kind: 'verified',
          en: 'Blocker prevented: Hiring agencies before 5 validated clinical buyer calls.',
          nl: 'Blokkade voorkomen: Bureaus inhuren vóór 5 gevalideerde gesprekken.',
        },
        {
          kind: 'assumption',
          en: 'Action hypothesis: Cap build spend at €500 until 3 clinic managers confirm hours lost.',
          nl: 'Actiehypothese: Beperk bouwkosten tot €500 totdat 3 praktijkmanagers urenverlies bevestigen.',
        },
      ],
    },
    verdict: {
      badge: 'PHASE 3 · PROCEED_WITH_CONDITIONS',
      titleEn: 'Automated Claims Reconciliation — Evidence Verdict',
      titleNl: 'Automatische Declaratiecontrole — Bewijsoordeel',
      metrics: [
        { labelEn: 'Direct Interviews', labelNl: 'Directe Interviews', value: '4 logged (Strength: DIRECT)', kind: 'verified' },
        { labelEn: 'Customer Survey Signals', labelNl: 'Klantonderzoek', value: '9 / 12 scored pain ≥ 4/5', kind: 'verified' },
        { labelEn: 'Unproven Beliefs Remaining', labelNl: 'Onbewezen Aannames', value: '1 pricing assumption pending', kind: 'assumption' },
      ],
      notes: [
        {
          kind: 'assumption',
          en: 'External-share status stays DRAFT until pricing tolerance is validated by an LOI or paid pilot.',
          nl: 'Deelstatus blijft DRAFT totdat prijsbereidheid door een LOI of betaalde pilot is bewezen.',
        },
        {
          kind: 'verified',
          en: 'PDF, HTML & revocable share-link export included with live claim provenance.',
          nl: 'Inclusief PDF, HTML en intrekbare deellinks met directe bronverwijzing.',
        },
      ],
    },
    blueprint: {
      badge: 'TOOLKIT · NL / EU FORMATION',
      titleEn: '2 Co-Founders — BV vs VOF & 48-Month Vesting',
      titleNl: '2 Oprichters — BV vs VOF & 48-Maanden Vesting',
      metrics: [
        { labelEn: 'Recommended Entity', labelNl: 'Aanbevolen Rechtsvorm', value: 'BV (Liability protection + equity split)', kind: 'verified' },
        { labelEn: 'Co-Founder Split', labelNl: 'Aandelenverdeling', value: '54% Tech IP / 46% Commercial + Cash', kind: 'assumption' },
        { labelEn: 'Vesting Schedule', labelNl: 'Vestingschema', value: '48 months · 1-year cliff (25% at mo 12)', kind: 'verified' },
      ],
      notes: [
        {
          kind: 'verified',
          en: 'Includes step-by-step KvK / notary / UBO checklist and 24-month burn projection.',
          nl: 'Inclusief stap-voor-stap KvK-, notaris- en UBO-checklist + 24-maands cashflow.',
        },
        {
          kind: 'assumption',
          en: 'Commercial partner hours valuation remains provisional until first 90-day review.',
          nl: 'Waardering van commerciële uren blijft voorlopig tot de eerste 90-dagen evaluatie.',
        },
      ],
    },
  };

  const PRESETS = {
    regulated: {
      startingPoint: 'regulated_high_risk',
      q_evidence: 'customerConversations',
      q_runway: 'threeToSixMonths',
      q_time: 'fiveToFifteenHours',
      en: {
        problem: 'Independent clinics lose 6 hours/week manually reconciling patient insurance claims',
        who: 'Clinic managers at 5–15 person medical practices in the Netherlands',
      },
      nl: {
        problem: 'Huisartsen verliezen 6 uur per week aan handmatige declaratiecontrole voor patiënten',
        who: 'Praktijkmanagers bij huisartsenpraktijken (5–15 medewerkers) in Nederland',
      },
    },
    sidehustle: {
      startingPoint: 'side_hustle',
      q_evidence: 'customerConversations',
      q_runway: 'sixPlusMonths',
      q_time: 'fiveToFifteenHours',
      en: {
        problem: 'Freelance architects spend 4 hours per proposal manually pricing municipal permit phases',
        who: 'Independent residential architects running 1–4 person studios in Benelux',
      },
      nl: {
        problem: 'Zelfstandig architecten besteden 4 uur per offerte aan het handmatig begroten van vergunningfasen',
        who: 'Zelfstandige woningbouwarchitecten met 1–4 medewerkers in de Benelux',
      },
    },
    early: {
      startingPoint: 'vague_idea',
      q_evidence: 'none',
      q_runway: 'underThreeMonths',
      q_time: 'underFiveHours',
      en: {
        problem: 'Help people organize their weekly errands faster',
        who: 'Everyone who feels busy during the week',
      },
      nl: {
        problem: 'Mensen helpen sneller boodschappen en taken te plannen',
        who: 'Iedereen die het druk heeft doordeweeks',
      },
    },
  };

  const SIM_CONFIGS = {
    baseline: {
      affected: [],
      edges: ['edge-founder-offer', 'edge-customer-offer', 'edge-offer-next'],
    },
    segment: {
      affected: ['offer', 'economics', 'next'],
      edges: ['edge-customer-offer', 'edge-customer-next', 'edge-offer-econ', 'edge-offer-next'],
      focusNode: 'customer',
    },
    runway: {
      affected: ['economics', 'next'],
      edges: ['edge-founder-offer', 'edge-founder-econ', 'edge-offer-econ', 'edge-offer-next'],
      focusNode: 'founder',
    },
  };

  /* Deterministic rule engine matching FirstSnapshotService._compute */
  const STARTING_POINT_PHASE = { vague_idea: 1, clear_idea: 2, side_hustle: 3, regulated_high_risk: 1 };
  const BROAD_AUDIENCES = ['everyone', 'all businesses', 'iedereen', 'alle bedrijven'];
  const REGULATED_KEYWORDS = [
    'legal', 'law', 'lawyer', 'lawyers', 'attorney', 'litigation', 'contract',
    'health', 'healthcare', 'medical', 'clinical', 'diagnosis', 'treatment',
    'therapy', 'pharma', 'pharmaceutical', 'drug', 'medicine', 'hospital', 'patient',
    'mental health', 'dentist', 'prescription', 'fda', 'hipaa', 'ce marking',
    'surveillance', 'biometric', 'biometrics', 'gdpr', 'data broker',
    'finance', 'financial', 'bank', 'banks', 'banking', 'investment', 'trading',
    'broker', 'lending', 'credit', 'loan', 'mortgage', 'insurance',
    'crypto', 'cryptocurrency', 'blockchain', 'defi', 'payment', 'payments',
    'securities', 'fca', 'mifid', 'aml', 'kyc', 'child', 'children', 'childcare',
    'school', 'schools', 'government', 'public sector', 'council', 'nhs', 'procurement', 'tender',
    'zorg', 'gezondheid', 'gezondheidszorg', 'medisch', 'medische', 'farmacie',
    'geneesmiddel', 'huisarts', 'huisartsen', 'tandarts', 'ziekenhuis', 'patienten', 'patiënten',
    'financien', 'financiën', 'financieel', 'financiële', 'financiele',
    'bankieren', 'verzekering', 'verzekeringen', 'juridisch', 'juridische',
    'advocaat', 'wapen', 'defensie', 'kind', 'kinderen', 'onderwijs', 'scholen',
    'krediet', 'lening', 'gokken', 'kansspel', 'overheid', 'publieke sector',
    'declaratie', 'declaraties', 'declaratiecontrole',
  ];

  function normalizeText(value) {
    return String(value || '')
      .toLowerCase()
      .replace(/[^\p{L}\p{N}\s]+/gu, ' ')
      .replace(/\s+/g, ' ')
      .trim();
  }

  function hasRegulatedKeyword(rawText) {
    if (/\bSEC\b/.test(String(rawText || ''))) return true;
    const padded = ' ' + normalizeText(rawText) + ' ';
    return REGULATED_KEYWORDS.some((kw) => padded.includes(' ' + normalizeText(kw) + ' '));
  }

  function computeSnapshot(startingPoint, answers, locale) {
    const isNl = locale === 'nl';
    const problem = (answers.q_problem || '').trim();
    const who = (answers.q_who || '').trim();
    const evidence = (answers.q_evidence || 'none').toLowerCase();
    const runway = (answers.q_runway || 'none').toLowerCase();
    const timePw = (answers.q_time || 'none').toLowerCase();

    const hasRunway = runway === 'threetosixmonths' || runway === 'sixplusmonths';
    const hasTime = timePw === 'fivetofifteenhours' || timePw === 'fifteenplushours';
    const hasEvidence = evidence === 'customerconversations' || evidence === 'validated';
    const hasProblem = problem.length >= 20;
    const paddedWho = ' ' + normalizeText(who) + ' ';
    const hasWho =
      who.length >= 15 && !BROAD_AUDIENCES.some((phrase) => paddedWho.includes(' ' + phrase + ' '));

    const isRegulated =
      startingPoint === 'regulated_high_risk' || hasRegulatedKeyword(problem + ' ' + who);

    const readinessScore = [hasRunway, hasTime, hasProblem, hasWho].filter(Boolean).length;
    const founderReadiness = readinessScore >= 3 ? 'HIGH' : readinessScore >= 2 ? 'MEDIUM' : 'LOW';
    const gaugePct = readinessScore >= 4 ? 90 : readinessScore === 3 ? 74 : readinessScore === 2 ? 52 : 28;

    let ideaClarity = 'ROUGH';
    if ((startingPoint === 'clear_idea' || startingPoint === 'side_hustle') && hasProblem && hasWho) {
      ideaClarity = 'CLEAR';
    } else if (!hasProblem && !hasWho) {
      ideaClarity = 'NONE';
    }

    const evidenceSignal = evidence === 'validated' ? 'EXISTS' : hasEvidence ? 'WEAK' : 'NONE';

    let stage;
    if (startingPoint === 'side_hustle') {
      stage = isNl ? 'Vroege Tractie Fase' : 'Early Traction Stage';
    } else if (startingPoint === 'regulated_high_risk' || isRegulated) {
      stage = isNl ? 'Hoog-Risico / Gereguleerde Fase' : 'High-Risk / Regulated Stage';
    } else if (startingPoint === 'clear_idea' && hasEvidence) {
      stage = isNl ? 'Conceptvalidatie Fase' : 'Concept Validation Stage';
    } else {
      stage = isNl ? 'Verkennende Ideefase' : 'Rough Idea Stage';
    }

    const risks = [];
    if (isRegulated) {
      risks.push(
        isNl
          ? 'Gereguleerd domein — juridische en compliance-review nodig vóór publieke stappen'
          : 'Regulated domain — legal/compliance review required before any public action'
      );
    }
    if (!hasRunway) {
      risks.push(
        isNl
          ? 'Financiële runway is beperkt — vermijd uitgaven vóór de eerste marktvalidatie'
          : 'Financial runway is limited — avoid spending before first validation'
      );
    }
    if (!hasTime) {
      risks.push(
        isNl
          ? 'Beschikbare tijd is zeer beperkt — leg een minimaal weekritme vast'
          : 'Time availability is very limited — set a minimum weekly commitment'
      );
    }
    if (!hasEvidence) {
      risks.push(
        isNl
          ? 'Nog geen marktbewijs — bouwen zonder klantvalidatie is faaloorzaak #1'
          : 'No market evidence yet — building before validation is the #1 cause of failure'
      );
    }
    if (!hasProblem) {
      risks.push(
        isNl
          ? 'Probleem is nog te kort of vaag — eerst scherp formuleren'
          : 'Problem is not clearly defined — first step is problem articulation'
      );
    }
    if (!hasWho) {
      risks.push(
        isNl
          ? 'Doelgroep is te breed — "iedereen" is geen klantsegment'
          : 'Target user is too broad — "everyone" is not a customer segment'
      );
    }

    const biggestRisk =
      risks[0] ||
      (isNl
        ? 'Rond Fase 1 af om eventuele blinde vlekken scherp te krijgen'
        : 'Complete Phase 1 to identify specific readiness gaps');

    const recommendedPhase = isRegulated ? 1 : STARTING_POINT_PHASE[startingPoint] || 1;

    let nextStep;
    if (isRegulated) {
      nextStep = isNl
        ? 'Allereerst: toets wet- en regelgeving (zoals AVG/MDR/Wft) voor jouw domein. Start daarna in Fase 1: Self Discovery.'
        : 'Before anything else: get legal and compliance guidance for your specific domain. Then begin Phase 1: Self Discovery.';
    } else if (startingPoint === 'side_hustle') {
      nextStep = isNl
        ? 'Rond Fase 3 (Marktonderzoek) af om te valideren wat werkt en waarom.'
        : 'Complete Phase 3: Market Research to validate what is working and why.';
    } else if (!hasEvidence) {
      nextStep = isNl
        ? 'Voordat je iets bouwt: voer 5 probleemgesprekken met potentiële klanten (Fase 3 validatie).'
        : 'Before building anything: talk to 5 potential customers about the problem (Phase 3 validation interview).';
    } else {
      nextStep = isNl
        ? 'Doorloop Fase 1: Self Discovery om je founder readiness en gepersonaliseerde route vast te leggen.'
        : 'Complete Phase 1: Self Discovery to understand your founder readiness and get a personalised route.';
    }

    const doNotDoYet = [];
    if (isRegulated) {
      doNotDoYet.push(
        isNl
          ? 'Lanceer of bouw nog geen product zonder juridische/compliance-check'
          : 'Do not launch, fundraise, or build any product without legal/compliance review'
      );
    }
    if (!hasRunway) {
      doNotDoYet.push(
        isNl
          ? 'Zeg je baan niet op en ga geen schulden aan vóór bewezen vraag'
          : 'Do not quit your job or take on debt before validating demand'
      );
    }
    if (!hasEvidence) {
      doNotDoYet.push(
        isNl
          ? 'Bouw nog geen code of platform — valideer eerst het probleem'
          : 'Do not build a product yet — validate the problem first'
      );
    }
    doNotDoYet.push(
      isNl
        ? 'Geef geen geld uit aan branding, notaris of dure software vóór Fase 3'
        : 'Do not spend money on branding, legal, or tech before Phase 3 is complete'
    );

    let aiPreparesNext;
    let founderDirection;
    if (isRegulated) {
      aiPreparesNext = isNl
        ? 'AI stelt direct je sectorgerichte compliance-checklist (AVG/MDR/Wft), risicolijst en aangepast validatiescript op.'
        : 'AI immediately drafts your domain compliance checklist, privacy/regulatory review brief, and compliant discovery script.';
      founderDirection = isNl
        ? 'Bevestig op hoofdlijnen of je dit gereguleerde domein wilt betreden en welke compliance-kaders acceptabel zijn.'
        : 'Confirm at top level whether you want to enter this regulated market and approve the compliance scope.';
    } else if (!hasEvidence) {
      aiPreparesNext = isNl
        ? 'AI genereert 5 interviewscripts op maat, een beknopte klantvragenlijst en analyseert je eerste antwoorden.'
        : 'AI drafts 5 tailored customer interview scripts, a pain-validation survey, and synthesizes findings into your brief.';
      founderDirection = isNl
        ? 'Kies voor welke concrete klantgroep AI de eerste 5 probleemgesprekken moet richten.'
        : 'Pick the specific buyer segment AI should target and validate first.';
    } else if (!hasRunway) {
      aiPreparesNext = isNl
        ? 'AI berekent je minimale no-code voorverkooproute en zet een kostenplafond in je financieel overzicht.'
        : 'AI models a zero-code pre-sell path and configures a strict €0-waste burn cap in your operating plan.';
      founderDirection = isNl
        ? 'Stel je urenlimiet en maximale financiële inzet vast zodat het plan binnen jouw grenzen blijft.'
        : 'Set your personal weekly hour cap and cash boundary so the execution plan protects your runway.';
    } else if (startingPoint === 'side_hustle') {
      aiPreparesNext = isNl
        ? 'AI structureert een positioneringspakket, prijsmodellen en een wekelijks side-hustle groeiritme.'
        : 'AI drafts positioning copy, pricing tiers, and a weekly side-hustle outreach cadence from your interview proof.';
      founderDirection = isNl
        ? 'Keur je prijsstelling en primaire groeikanaal goed voor jouw beschikbare uren.'
        : 'Approve your preferred pricing posture and primary acquisition channel.';
    } else {
      aiPreparesNext = isNl
        ? 'AI koppelt je invoer aan Fase 1–4 modellen en zet de eerste versie van je venture-blueprint klaar.'
        : 'AI populates your Step 0–4 knowledge graph and drafts your venture brief, buyer map, and economics baseline.';
      founderDirection = isNl
        ? 'Bepaal de koers op hoofdlijnen: welk bedrijfstype en welke doelklant passen bij jouw lange-termijndoel.'
        : 'Set the top-level direction: confirm which venture model and customer promise fits your long-term goal.';
    }

    return {
      stage,
      founderReadiness,
      gaugePct,
      ideaClarity,
      evidenceSignal,
      recommendedPhase,
      isRegulated,
      biggestRisk,
      nextStep,
      aiPreparesNext,
      founderDirection,
      doNotDoYet: doNotDoYet.slice(0, 3),
    };
  }

  let currentLocale = 'en';
  let currentSim = 'baseline';
  let activeNode = 'offer';
  let currentStage = 0;
  let currentTab = 'readiness';
  let currentLens = 'all';
  let lastSubmittedInput = null;
  let lastSnapshot = null;

  function resolvePath(obj, path) {
    return path.split('.').reduce((acc, part) => (acc == null ? undefined : acc[part]), obj);
  }

  function createEl(tag, className, text) {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (text !== undefined) el.textContent = text;
    return el;
  }

  function renderGraph() {
    const dict = COPY[currentLocale] || COPY.en;
    const sim = SIM_CONFIGS[currentSim] || SIM_CONFIGS.baseline;

    document.querySelectorAll('.scenario-pill').forEach((btn) => {
      btn.setAttribute('aria-pressed', String(btn.getAttribute('data-sim') === currentSim));
    });

    document.querySelectorAll('.graph-edge').forEach((edge) => {
      edge.classList.remove('is-active', 'is-ripple');
      if (sim.edges.includes(edge.id)) {
        edge.classList.add(currentSim === 'baseline' ? 'is-active' : 'is-ripple');
      }
    });

    document.querySelectorAll('.graph-node').forEach((nodeEl) => {
      const id = nodeEl.getAttribute('data-node');
      const affected = sim.affected.includes(id);
      nodeEl.classList.toggle('is-affected', affected);
      nodeEl.setAttribute('aria-pressed', String(id === activeNode));
      const badge = nodeEl.querySelector('[data-node-badge]');
      if (badge) {
        badge.textContent = affected ? dict.statusReview : dict.statusSynced;
      }
    });

    const tagEl = document.getElementById('graph-readout-tag');
    const linksEl = document.getElementById('graph-readout-links');
    const textEl = document.getElementById('graph-readout-text');
    if (!tagEl || !linksEl || !textEl) return;

    if (currentSim !== 'baseline' && activeNode === sim.focusNode && dict.simReadouts[currentSim]) {
      const r = dict.simReadouts[currentSim];
      tagEl.textContent = r.tag;
      linksEl.textContent = r.links;
      textEl.textContent = r.text;
    } else {
      const n = dict.nodes[activeNode] || dict.nodes.offer;
      tagEl.textContent = n.tag;
      linksEl.textContent = n.links;
      textEl.textContent = n.text;
    }
  }

  function renderStage(idx) {
    const dict = COPY[currentLocale] || COPY.en;
    currentStage = ((idx % dict.stages.length) + dict.stages.length) % dict.stages.length;
    const stage = dict.stages[currentStage];

    document.querySelectorAll('#stage-rail [role="tab"]').forEach((btn, i) => {
      btn.setAttribute('aria-selected', String(i === currentStage));
    });

    const fill = document.getElementById('stage-progress-fill');
    if (fill) {
      fill.style.width = ((currentStage + 1) / dict.stages.length) * 100 + '%';
    }

    const panel = document.getElementById('stage-inspector');
    if (!panel) return;
    panel.textContent = '';

    const left = createEl('div');
    left.appendChild(createEl('div', 'inspector-badge', stage.badge));
    left.appendChild(createEl('h3', 'inspector-title', stage.title));
    left.appendChild(createEl('p', 'inspector-desc', stage.desc));

    const gateBox = createEl('div', 'gate-box');
    gateBox.appendChild(createEl('div', 'gate-label', dict.gateLabel));
    gateBox.appendChild(createEl('p', 'gate-text', stage.gate));
    left.appendChild(gateBox);

    if (stage.aiExec && stage.youDirect) {
      const split = createEl('div', 'ai-split-grid');
      const aiCard = createEl('div', 'ai-split-card ai-split-card--ai');
      aiCard.appendChild(createEl('div', 'ai-split-label', dict.aiExecLabel));
      aiCard.appendChild(createEl('p', 'ai-split-text', stage.aiExec));
      split.appendChild(aiCard);

      const dirCard = createEl('div', 'ai-split-card');
      dirCard.appendChild(createEl('div', 'ai-split-label', dict.youDirectLabel));
      dirCard.appendChild(createEl('p', 'ai-split-text', stage.youDirect));
      split.appendChild(dirCard);
      left.appendChild(split);
    }

    const feeds = createEl('div', 'feeds-row');
    feeds.appendChild(createEl('span', 'feeds-label', dict.feedsLabel));
    stage.feeds.forEach((f) => feeds.appendChild(createEl('span', 'feed-tag', f)));
    left.appendChild(feeds);

    const right = createEl('div', 'workspace-mini');
    const head = createEl('div', 'workspace-mini-head');
    head.appendChild(createEl('span', '', dict.workspacePreviewTag));
    head.appendChild(createEl('span', '', String(currentStage === 0 ? 'STEP 0' : 'PHASE ' + currentStage)));
    right.appendChild(head);
    right.appendChild(createEl('div', 'workspace-mini-metric', stage.metric));
    right.appendChild(createEl('p', 'workspace-mini-caption', stage.caption));

    const ul = createEl('ul', 'workspace-mini-checks');
    stage.checks.forEach((c) => {
      const li = createEl('li');
      li.insertAdjacentHTML(
        'afterbegin',
        '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/></svg>'
      );
      li.appendChild(createEl('span', '', c));
      ul.appendChild(li);
    });
    right.appendChild(ul);

    panel.appendChild(left);
    panel.appendChild(right);
  }

  function renderDeliverable() {
    const dict = COPY[currentLocale] || COPY.en;
    const sample = SAMPLES[currentTab] || SAMPLES.readiness;
    const isNl = currentLocale === 'nl';

    document.querySelectorAll('#deliverables-tablist [role="tab"]').forEach((btn) => {
      btn.setAttribute('aria-selected', String(btn.getAttribute('data-tab') === currentTab));
    });

    document.querySelectorAll('[data-lens]').forEach((btn) => {
      btn.setAttribute('aria-pressed', String(btn.getAttribute('data-lens') === currentLens));
    });

    const panel = document.getElementById('deliverable-panel');
    if (!panel) return;
    panel.setAttribute('aria-labelledby', 'tab-' + currentTab);
    panel.textContent = '';

    const head = createEl('div', 'deliverable-head');
    head.appendChild(createEl('h3', 'deliverable-title', isNl ? sample.titleNl : sample.titleEn));
    head.appendChild(createEl('span', 'deliverable-badge', sample.badge));
    panel.appendChild(head);

    const grid = createEl('div', 'metrics-grid');
    sample.metrics.forEach((m) => {
      const box = createEl('div', 'metric-box');
      if (currentLens !== 'all') {
        if (m.kind !== currentLens) box.classList.add('is-dimmed');
        else box.classList.add(m.kind === 'verified' ? 'is-highlighted' : 'is-assumption-highlight');
      }
      const top = createEl('div', 'metric-top');
      top.appendChild(createEl('span', 'metric-label', isNl ? m.labelNl : m.labelEn));
      const tagClass = m.kind === 'verified' ? 'proof-chip proof-verified' : 'proof-chip proof-assumption';
      const tagText = m.kind === 'verified' ? dict.proofTagVerified : dict.proofTagAssumption;
      top.appendChild(createEl('span', tagClass, tagText));
      box.appendChild(top);
      box.appendChild(createEl('div', 'metric-val', m.value));
      grid.appendChild(box);
    });
    panel.appendChild(grid);

    const ul = createEl('ul', 'deliverable-notes');
    sample.notes.forEach((n) => {
      const li = createEl('li');
      if (currentLens !== 'all' && n.kind !== currentLens) li.classList.add('is-dimmed');
      const iconColor = n.kind === 'verified' ? '#34d399' : '#fbbf24';
      li.insertAdjacentHTML(
        'afterbegin',
        `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="${iconColor}" stroke-width="2" style="flex-shrink:0;margin-top:0.15rem;" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/></svg>`
      );
      li.appendChild(createEl('span', '', isNl ? n.nl : n.en));
      ul.appendChild(li);
    });
    panel.appendChild(ul);
  }

  function renderStressIdle() {
    const dict = COPY[currentLocale] || COPY.en;
    const container = document.getElementById('stress-result-panel');
    if (!container) return;
    container.textContent = '';

    const wrap = createEl('div');
    wrap.style.cssText = 'display:flex;height:100%;flex-direction:column;justify-content:center;gap:0.9rem;padding-block:0.75rem;';
    wrap.insertAdjacentHTML(
      'afterbegin',
      '<svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="#22d3ee" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/></svg>'
    );
    const h3 = createEl('h3', '', dict.stressIdleTitle);
    h3.style.cssText = 'margin:0;font-family:var(--font-display);font-size:1.2rem;font-weight:700;color:#fff;';
    wrap.appendChild(h3);

    const p = createEl('p', '', dict.stressIdleDesc);
    p.style.cssText = 'margin:0;font-size:0.9rem;line-height:1.6;color:var(--text-2);';
    wrap.appendChild(p);

    const ul = createEl('ul');
    ul.style.cssText = 'margin:0;padding-left:1.1rem;display:grid;gap:0.42rem;font-size:0.82rem;color:var(--text-3);';
    dict.stressIdleBullets.forEach((b) => ul.appendChild(createEl('li', '', b)));
    wrap.appendChild(ul);
    container.appendChild(wrap);
  }

  function renderStressResult(preview) {
    lastSnapshot = preview;
    const dict = COPY[currentLocale] || COPY.en;
    const isNl = currentLocale === 'nl';
    const container = document.getElementById('stress-result-panel');
    if (!container) return;
    container.textContent = '';

    const top = createEl('div');

    const head = createEl('div', 'result-top');
    const title = createEl('span', '', isNl ? 'Indicatieve snapshot' : 'Indicative snapshot');
    title.style.cssText = 'font-family:var(--font-mono);font-size:0.74rem;font-weight:600;text-transform:uppercase;color:var(--cyan);';
    head.appendChild(title);
    head.appendChild(
      createEl(
        'span',
        'phase-badge',
        isNl ? 'Aanbevolen fase: ' + preview.recommendedPhase : 'Recommended Phase ' + preview.recommendedPhase
      )
    );
    top.appendChild(head);

    if (preview.isRegulated) {
      top.appendChild(
        createEl(
          'div',
          'alert-regulated',
          isNl
            ? 'Regulatoire drempel gedetecteerd — controleer wet- en regelgeving (bijv. AVG, MDR, Wft) voordat je live bouwt.'
            : 'Regulated domain signal detected — verify compliance rules before building.'
        )
      );
    }

    const r = 30;
    const circ = 2 * Math.PI * r;
    const offset = circ * (1 - preview.gaugePct / 100);
    const gaugeRow = createEl('div', 'gauge-row');
    const gaugeWrap = createEl('div', 'gauge-wrap');
    gaugeWrap.innerHTML =
      `<svg class="gauge-svg" viewBox="0 0 72 72" aria-hidden="true">` +
      `<circle class="gauge-track" cx="36" cy="36" r="${r}" />` +
      `<circle class="gauge-fill" cx="36" cy="36" r="${r}" stroke-dasharray="${circ.toFixed(1)}" stroke-dashoffset="${offset.toFixed(1)}" />` +
      `</svg>` +
      `<span class="gauge-val">${preview.gaugePct}%</span>`;
    gaugeRow.appendChild(gaugeWrap);

    const chips = createEl('div', 'result-chips');
    [
      [isNl ? 'Gereedheid' : 'Readiness', preview.founderReadiness],
      [isNl ? 'Helderheid' : 'Idea clarity', preview.ideaClarity],
      [isNl ? 'Bewijs' : 'Evidence', preview.evidenceSignal],
    ].forEach(([lbl, val]) => {
      const c = createEl('div', 'result-chip');
      c.appendChild(createEl('div', 'result-chip-label', lbl));
      c.appendChild(createEl('div', 'result-chip-value', val));
      chips.appendChild(c);
    });
    gaugeRow.appendChild(chips);
    top.appendChild(gaugeRow);

    const stageBlock = createEl('div', 'result-block');
    const stageH = createEl('h3', '', isNl ? 'Venture-stadium' : 'Venture stage');
    stageH.style.color = 'var(--text-3)';
    stageBlock.appendChild(stageH);
    const stageP = createEl('p', '', preview.stage);
    stageP.style.cssText = 'font-weight:700;color:#fff;';
    stageBlock.appendChild(stageP);
    top.appendChild(stageBlock);

    const riskCard = createEl('div', 'risk-card');
    const riskHead = createEl('div', 'risk-card-head');
    riskHead.insertAdjacentHTML(
      'afterbegin',
      '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M12 9v4"/><path d="M12 17h.01"/></svg>'
    );
    riskHead.appendChild(createEl('span', '', isNl ? 'Grootste huidige risico' : 'Biggest current risk'));
    riskCard.appendChild(riskHead);
    riskCard.appendChild(createEl('p', '', preview.biggestRisk));
    top.appendChild(riskCard);

    const nextBlock = createEl('div', 'result-block');
    const nextH = createEl('h3', '', isNl ? 'Eerstvolgende concrete stap' : 'Concrete next step');
    nextH.style.color = 'var(--emerald)';
    nextBlock.appendChild(nextH);
    nextBlock.appendChild(createEl('p', '', preview.nextStep));
    top.appendChild(nextBlock);

    if (preview.aiPreparesNext && preview.founderDirection) {
      const edGrid = createEl('div', 'exec-direction-grid');
      const execBox = createEl('div', 'exec-box');
      execBox.appendChild(createEl('h3', '', isNl ? 'Wat AI direct voorbereidt' : 'AI prepares next'));
      execBox.appendChild(createEl('p', '', preview.aiPreparesNext));
      edGrid.appendChild(execBox);

      const dirBox = createEl('div', 'direction-box');
      dirBox.appendChild(createEl('h3', '', isNl ? 'Jouw koers op hoofdlijnen' : 'Your top-level direction'));
      dirBox.appendChild(createEl('p', '', preview.founderDirection));
      edGrid.appendChild(dirBox);
      top.appendChild(edGrid);
    }

    const avoidBlock = createEl('div', 'result-block');
    const avoidH = createEl('h3', '', isNl ? 'Wat je NU nog NIET moet doen' : 'What NOT to do yet');
    avoidH.style.color = 'var(--text-3)';
    avoidBlock.appendChild(avoidH);
    const ul = createEl('ul');
    preview.doNotDoYet.forEach((item) => ul.appendChild(createEl('li', '', item)));
    avoidBlock.appendChild(ul);
    top.appendChild(avoidBlock);

    const actions = createEl('div', 'result-actions');
    const footLabel = createEl(
      'span',
      '',
      isNl ? '0 AI-credits gebruikt · Lokaal berekend' : '0 AI credits used · Computed locally'
    );
    footLabel.style.cssText = 'font-family:var(--font-mono);font-size:0.72rem;color:var(--text-3);';
    actions.appendChild(footLabel);

    const copyBtn = createEl('button', 'copy-btn');
    copyBtn.type = 'button';
    copyBtn.id = 'copy-diagnostic-btn';
    copyBtn.insertAdjacentHTML(
      'afterbegin',
      '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect width="14" height="14" x="8" y="8" rx="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg>'
    );
    const copyLabel = createEl('span', '', dict.copyDiagnostic);
    copyBtn.appendChild(copyLabel);
    copyBtn.addEventListener('click', () => {
      const summary = [
        `Changepreneurship 60s Snapshot (${preview.stage})`,
        `Recommended Phase: ${preview.recommendedPhase} | Readiness: ${preview.founderReadiness} (${preview.gaugePct}%)`,
        `Biggest Risk: ${preview.biggestRisk}`,
        `Next Step: ${preview.nextStep}`,
        `AI Prepares Next: ${preview.aiPreparesNext}`,
        `Founder Direction Needed: ${preview.founderDirection}`,
        `Do Not Do Yet:\n- ${preview.doNotDoYet.join('\n- ')}`,
      ].join('\n');
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(summary).then(() => {
          copyLabel.textContent = dict.copiedDiagnostic;
          setTimeout(() => { copyLabel.textContent = dict.copyDiagnostic; }, 1800);
        }).catch(() => {
          copyLabel.textContent = dict.copiedDiagnostic;
          setTimeout(() => { copyLabel.textContent = dict.copyDiagnostic; }, 1800);
        });
      } else {
        copyLabel.textContent = dict.copiedDiagnostic;
        setTimeout(() => { copyLabel.textContent = dict.copyDiagnostic; }, 1800);
      }
    });
    actions.appendChild(copyBtn);

    container.appendChild(top);
    container.appendChild(actions);
  }

  function applyPreset(key) {
    const preset = PRESETS[key];
    if (!preset) return;
    const textSet = currentLocale === 'nl' ? preset.nl : preset.en;
    const spEl = document.getElementById('starting-point');
    const evEl = document.getElementById('q-evidence');
    const prEl = document.getElementById('q-problem');
    const whEl = document.getElementById('q-who');
    const rwEl = document.getElementById('q-runway');
    const tmEl = document.getElementById('q-time');
    const errEl = document.getElementById('stress-error');

    if (spEl) spEl.value = preset.startingPoint;
    if (evEl) evEl.value = preset.q_evidence;
    if (prEl) prEl.value = textSet.problem;
    if (whEl) whEl.value = textSet.who;
    if (rwEl) rwEl.value = preset.q_runway;
    if (tmEl) tmEl.value = preset.q_time;
    if (errEl) { errEl.textContent = ''; errEl.hidden = true; }

    lastSubmittedInput = {
      startingPoint: preset.startingPoint,
      answers: {
        q_evidence: preset.q_evidence,
        q_problem: textSet.problem,
        q_who: textSet.who,
        q_runway: preset.q_runway,
        q_time: preset.q_time,
      },
    };
    renderStressResult(computeSnapshot(preset.startingPoint, lastSubmittedInput.answers, currentLocale));
  }

  function applyTranslations() {
    const dict = COPY[currentLocale] || COPY.en;
    document.documentElement.lang = currentLocale;
    document.title = dict.pageTitle;
    const metaDesc = document.querySelector('meta[name="description"]');
    if (metaDesc) metaDesc.setAttribute('content', dict.metaDescription);

    document.querySelectorAll('[data-i18n]').forEach((el) => {
      const val = resolvePath(dict, el.getAttribute('data-i18n'));
      if (typeof val === 'string') el.textContent = val;
    });
    document.querySelectorAll('[data-i18n-aria]').forEach((el) => {
      const val = resolvePath(dict, el.getAttribute('data-i18n-aria'));
      if (typeof val === 'string') el.setAttribute('aria-label', val);
    });
    document.querySelectorAll('[data-i18n-placeholder]').forEach((el) => {
      const val = resolvePath(dict, el.getAttribute('data-i18n-placeholder'));
      if (typeof val === 'string') el.setAttribute('placeholder', val);
    });
    document.querySelectorAll('[data-lang-btn]').forEach((btn) => {
      btn.setAttribute('aria-pressed', String(btn.getAttribute('data-lang-btn') === currentLocale));
    });

    renderGraph();
    renderStage(currentStage);
    renderDeliverable();
    if (lastSubmittedInput && lastSnapshot) {
      renderStressResult(
        computeSnapshot(lastSubmittedInput.startingPoint, lastSubmittedInput.answers, currentLocale)
      );
    } else {
      renderStressIdle();
    }
  }

  function setupMotionAndSpotlight() {
    const progressEl = document.getElementById('scroll-progress');
    if (progressEl) {
      const updateProgress = () => {
        const doc = document.documentElement;
        const max = doc.scrollHeight - window.innerHeight;
        const ratio = max > 0 ? Math.min(1, Math.max(0, window.scrollY / max)) : 0;
        progressEl.style.transform = `scaleX(${ratio.toFixed(4)})`;
      };
      window.addEventListener('scroll', updateProgress, { passive: true });
      updateProgress();
    }

    if (window.matchMedia('(hover: hover) and (pointer: fine)').matches) {
      document.querySelectorAll('[data-spotlight]').forEach((card) => {
        card.addEventListener('pointermove', (e) => {
          const rect = card.getBoundingClientRect();
          card.style.setProperty('--mx', (e.clientX - rect.left) + 'px');
          card.style.setProperty('--my', (e.clientY - rect.top) + 'px');
        });
      });
    }

    if ('IntersectionObserver' in window) {
      document.documentElement.classList.add('js-ready');
      const observer = new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (entry.isIntersecting) {
              entry.target.classList.add('is-visible');
              observer.unobserve(entry.target);
            }
          });
        },
        { threshold: 0.08 }
      );
      document.querySelectorAll('[data-reveal]').forEach((el) => observer.observe(el));
    }
  }

  function init() {
    const params = new URLSearchParams(window.location.search);
    const paramLang = params.get('lang');
    let savedLang = null;
    try { savedLang = window.localStorage.getItem(LOCALE_KEY); } catch { savedLang = null; }
    if (paramLang === 'nl' || paramLang === 'en') currentLocale = paramLang;
    else if (savedLang === 'nl' || savedLang === 'en') currentLocale = savedLang;

    document.querySelectorAll('[data-lang-btn]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const nextLang = btn.getAttribute('data-lang-btn');
        if (nextLang !== 'en' && nextLang !== 'nl') return;
        currentLocale = nextLang;
        try { window.localStorage.setItem(LOCALE_KEY, nextLang); } catch { /* ignore */ }
        applyTranslations();
      });
    });

    document.querySelectorAll('.scenario-pill').forEach((btn) => {
      btn.addEventListener('click', () => {
        currentSim = btn.getAttribute('data-sim') || 'baseline';
        activeNode = SIM_CONFIGS[currentSim]?.focusNode || 'offer';
        renderGraph();
      });
    });

    document.querySelectorAll('.graph-node').forEach((btn) => {
      btn.addEventListener('click', () => {
        activeNode = btn.getAttribute('data-node') || 'offer';
        renderGraph();
      });
    });

    const stageTabs = Array.from(document.querySelectorAll('#stage-rail [role="tab"]'));
    stageTabs.forEach((btn, idx) => {
      btn.addEventListener('click', () => renderStage(idx));
      btn.addEventListener('keydown', (e) => {
        if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
        e.preventDefault();
        const next = (idx + (e.key === 'ArrowRight' ? 1 : -1) + stageTabs.length) % stageTabs.length;
        stageTabs[next].focus();
        renderStage(next);
      });
    });
    document.getElementById('stage-prev')?.addEventListener('click', () => renderStage(currentStage - 1));
    document.getElementById('stage-next')?.addEventListener('click', () => renderStage(currentStage + 1));

    document.querySelectorAll('[data-preset]').forEach((btn) => {
      btn.addEventListener('click', () => applyPreset(btn.getAttribute('data-preset')));
    });

    const delivTabs = Array.from(document.querySelectorAll('#deliverables-tablist [role="tab"]'));
    delivTabs.forEach((btn, idx) => {
      btn.addEventListener('click', () => {
        currentTab = btn.getAttribute('data-tab') || 'readiness';
        renderDeliverable();
      });
      btn.addEventListener('keydown', (e) => {
        if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
        e.preventDefault();
        const target = delivTabs[(idx + (e.key === 'ArrowRight' ? 1 : -1) + delivTabs.length) % delivTabs.length];
        target.focus();
        currentTab = target.getAttribute('data-tab') || 'readiness';
        renderDeliverable();
      });
    });

    document.querySelectorAll('[data-lens]').forEach((btn) => {
      btn.addEventListener('click', () => {
        currentLens = btn.getAttribute('data-lens') || 'all';
        renderDeliverable();
      });
    });

    const form = document.getElementById('stress-test-form');
    const errorEl = document.getElementById('stress-error');
    if (form) {
      form.addEventListener('submit', (e) => {
        e.preventDefault();
        const dict = COPY[currentLocale] || COPY.en;
        const startingPoint = document.getElementById('starting-point')?.value || 'vague_idea';
        const answers = {
          q_evidence: document.getElementById('q-evidence')?.value || 'none',
          q_problem: document.getElementById('q-problem')?.value || '',
          q_who: document.getElementById('q-who')?.value || '',
          q_runway: document.getElementById('q-runway')?.value || 'none',
          q_time: document.getElementById('q-time')?.value || 'underFiveHours',
        };
        if (!answers.q_problem.trim() || !answers.q_who.trim()) {
          if (errorEl) { errorEl.textContent = dict.stressErrorMissing; errorEl.hidden = false; }
          return;
        }
        if (errorEl) { errorEl.textContent = ''; errorEl.hidden = true; }
        lastSubmittedInput = { startingPoint, answers };
        renderStressResult(computeSnapshot(startingPoint, answers, currentLocale));
      });
    }

    setupMotionAndSpotlight();
    applyTranslations();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
