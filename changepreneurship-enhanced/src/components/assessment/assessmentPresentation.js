/** Founder-facing copy only. IDs, answer shapes and assessment rules are not presentation. */
export const SECTION_PRESENTATION = Object.freeze({
  2: {
    'core-alignment': ['What suits you', 'Wat bij je past'],
    'skills-assessment': ['Your strengths', 'Jouw sterke punten'],
    'problem-identification': ['Problems worth solving', 'Problemen om op te lossen'],
    'market-promise': ['Your customer promise', 'Jouw klantbelofte'],
    'opportunity-scoring': ['What matters to you', 'Wat jij belangrijk vindt'],
    results: ['Review your answers', 'Controleer je antwoorden'],
  },
  3: {
    'competitive-analysis': ['Alternatives & competitors', 'Alternatieven en concurrenten'],
    'customer-research': ['Understand your customers', 'Je klanten begrijpen'],
    'stakeholder-mapping': ['People & organizations', 'Mensen en organisaties'],
    'problem-classification': ['Understand the problem', 'Het probleem begrijpen'],
    'market-validation': ['Test customer demand', 'Toets of er behoefte is'],
    'research-insights': ['Review your answers', 'Controleer je antwoorden'],
  },
  4: {
    'customer-segmentation': ['Your customer groups', 'Jouw klantgroepen'],
    'value-proposition': ['Why customers choose you', 'Waarom klanten jou kiezen'],
    'business-model': ['How your business works', 'Hoe je onderneming werkt'],
    'financial-planning': ['Your financial plan', 'Jouw financiële plan'],
    'operational-strategy': ['What you need', 'Wat je nodig hebt'],
    'go-to-market': ['Reach your first customers', 'Je eerste klanten bereiken'],
    'business-plan': ['Your business overview', 'Je onderneming in beeld'],
  },
  5: {
    'test-design': ['What you tested', 'Wat je hebt getest'],
    method: ['How you tested', 'Hoe je hebt getest'],
    response: ['How people responded', 'Hoe mensen reageerden'],
    evidence: ['What you learned', 'Wat je hebt geleerd'],
    results: ['Your test outcome', 'Jouw testuitkomst'],
  },
  6: {
    'venture-summary': ['Your business today', 'Je onderneming nu'],
    'financial-model': ['Income, costs & funding', 'Inkomsten, kosten en geld'],
    'go-to-market': ['Reach your first customers', 'Je eerste klanten bereiken'],
    operations: ['Daily work & legal matters', 'Dagelijks werk en regels'],
    'risk-roadmap': ['Risks & next steps', 'Risico’s en vervolgstappen'],
    results: ['Your building overview', 'Jouw bouwoverzicht'],
  },
  7: {
    traction: ['Your first real responses', 'Je eerste echte reacties'],
    conversion: ['From interest to commitment', 'Van interesse naar deelname'],
    delivery: ['Delivering what you promise', 'Waarmaken wat je belooft'],
    'financial-reality': ['Actual income & costs', 'Werkelijke inkomsten en kosten'],
    'customer-response': ['What customers experienced', 'Wat klanten ervaren'],
    'founder-performance': ['How you carried it out', 'Hoe jij het hebt aangepakt'],
    results: ['Your real-world results', 'Jouw praktijkresultaten'],
  },
})

// Every pair is [English, Dutch]. Only display fields can be copied to a question.
export const QUESTION_PRESENTATION = Object.freeze({
  '3:stakeholder-ecosystem': {
    question: ['Which people and organizations can affect your business?', 'Welke mensen en organisaties hebben invloed op je onderneming?'],
    description: ['Consider who uses your offer, helps you deliver it, sets the rules, or is affected by your work.', 'Denk aan wie je aanbod gebruikt, helpt leveren, regels stelt of gevolgen ondervindt van je werk.'],
    helpText: ['Include people who support your plans and those whose needs or concerns you must address.', 'Neem zowel mensen die je plannen steunen als mensen met andere belangen of zorgen mee.'],
  },
  '3:problem-type': {
    question: ['Is the solution already known, or do you still need to discover what works?', 'Is de oplossing al bekend, of moet je nog ontdekken wat werkt?'],
    helpText: ['Choose whether this mainly needs putting a known solution into practice, learning through tests, or a combination.', 'Kies of je vooral een bekende oplossing moet uitvoeren, via tests moet leren wat werkt, of allebei.'],
    options: {
      technical: { label: ['A known solution', 'Een bekende oplossing'], description: ['The solution is understood; it needs to be put into practice.', 'De oplossing is bekend en moet nog worden uitgevoerd.'] },
      adaptive: { label: ['Still discovering what works', 'Nog ontdekken wat werkt'], description: ['There is no clear solution yet; learning and testing are needed.', 'Er is nog geen duidelijke oplossing; leren en testen zijn nodig.'] },
      hybrid: { label: ['Some of both', 'Een combinatie'], description: ['Some parts are known, while others still need investigation.', 'Sommige onderdelen zijn bekend, andere moet je nog onderzoeken.'] },
    },
  },
  '4:target-segments': {
    question: ['Which groups of customers will you help?', 'Welke groepen klanten ga je helpen?'],
    description: ['Describe the different groups you want to serve and what each group needs.', 'Beschrijf de verschillende groepen die je wilt helpen en wat zij nodig hebben.'],
    helpText: ['Focus on no more than two or three groups. Serving a few groups well is better than trying to serve everyone.', 'Richt je op maximaal twee of drie groepen. Een paar groepen goed helpen is beter dan iedereen tegelijk proberen te helpen.'],
  },
  '4:segment-priority': {
    question: ['Which customer group will you help first, and why?', 'Welke klantgroep help je als eerste, en waarom?'],
    placeholder: ['Describe who comes first, why their need matters, and how you can reach them.', 'Beschrijf wie eerst komt, waarom hun behoefte belangrijk is en hoe je hen kunt bereiken.'],
    helpText: ['Consider their need, willingness to pay, and how easily you can reach them.', 'Kijk naar hun behoefte, bereidheid om te betalen en hoe goed je hen kunt bereiken.'],
  },
  '4:value-proposition-canvas': {
    question: ['What do your customers need, and how does your offer help?', 'Wat hebben je klanten nodig, en hoe helpt jouw aanbod?'],
    description: ['Connect what customers want to achieve with the help your product or service provides.', 'Verbind wat klanten willen bereiken met de hulp die jouw product of dienst biedt.'],
    placeholder: ['What you offer:\n\nBenefits you create:\n\nProblems you reduce:\n\nWhat customers need to get done:\n\nOutcomes customers want:\n\nFrustrations and obstacles they face:', 'Wat je aanbiedt:\n\nVoordelen die je oplevert:\n\nProblemen die je vermindert:\n\nWat klanten willen doen of bereiken:\n\nResultaten die klanten wensen:\n\nFrustraties en obstakels die zij ervaren:'],
    helpText: ['Cover each topic, using concrete examples. Show how your offer fits the customer’s needs.', 'Neem elk onderwerp mee en gebruik concrete voorbeelden. Laat zien hoe je aanbod aansluit op de behoefte van je klant.'],
  },
  '4:unique-selling-proposition': {
    question: ['Why would customers choose you over the alternatives?', 'Waarom zouden klanten jou kiezen in plaats van een ander?'],
    placeholder: ['In one clear sentence, explain the distinctive benefit you provide.', 'Beschrijf in één duidelijke zin welk onderscheidend voordeel jij biedt.'],
    helpText: ['Be specific about what makes your offer different and useful to customers.', 'Wees concreet over wat jouw aanbod anders en nuttig maakt voor klanten.'],
  },
  '4:business-model-canvas': {
    question: ['How will your business serve customers, operate, and cover its costs?', 'Hoe helpt je onderneming klanten, voer je het werk uit en dek je de kosten?'],
    description: ['Describe how the main parts of your business work together.', 'Beschrijf hoe de belangrijkste onderdelen van je onderneming samenwerken.'],
    placeholder: ['Who you work with:\n\nWhat you do to deliver your offer:\n\nPeople, tools and resources you need:\n\nWhat you offer each customer group:\n\nHow you work with customers:\n\nHow you reach customers:\n\nYour main costs:\n\nHow money comes in:', 'Met wie je samenwerkt:\n\nWat je doet om je aanbod te leveren:\n\nMensen, middelen en hulpmiddelen die je nodig hebt:\n\nWat je elke klantgroep biedt:\n\nHoe je met klanten werkt:\n\nHoe je klanten bereikt:\n\nJe belangrijkste kosten:\n\nHoe er geld binnenkomt:'],
    helpText: ['Include all eight topics and explain how they fit together. Keep assumptions separate from what you already know.', 'Neem alle acht onderwerpen mee en beschrijf hoe ze samenhangen. Maak onderscheid tussen aannames en wat je al weet.'],
  },
  '4:revenue-model': {
    question: ['How will your business mainly receive money?', 'Hoe komt er voornamelijk geld binnen bij je onderneming?'],
    helpText: ['Choose the payment approach that fits your offer and how customers want to buy it.', 'Kies de manier van betalen die past bij je aanbod en hoe klanten het willen kopen.'],
  },
  '4:financial-projections': {
    question: ['What income, costs and funding do you expect over the next three years?', 'Welke inkomsten, kosten en financiering verwacht je in de komende drie jaar?'],
    description: ['Estimate each year and record the assumptions behind your numbers.', 'Maak per jaar een schatting en vermeld de aannames achter je bedragen.'],
    placeholder: ['Year 1 income: €\nYear 1 costs: €\nYear 1 balance: €\n\nYear 2 income: €\nYear 2 costs: €\nYear 2 balance: €\n\nYear 3 income: €\nYear 3 costs: €\nYear 3 balance: €\n\nFunding needed, assumptions and notes:', 'Jaar 1 inkomsten: €\nJaar 1 kosten: €\nJaar 1 saldo: €\n\nJaar 2 inkomsten: €\nJaar 2 kosten: €\nJaar 2 saldo: €\n\nJaar 3 inkomsten: €\nJaar 3 kosten: €\nJaar 3 saldo: €\n\nBenodigde financiering, aannames en toelichting:'],
    helpText: ['Use your research and actual costs where available. Clearly mark estimates and uncertainty.', 'Gebruik je onderzoek en werkelijke kosten waar mogelijk. Geef duidelijk aan wat een schatting is en wat onzeker blijft.'],
  },
  '4:key-resources': {
    question: ['Which people, tools, knowledge and money will you need?', 'Welke mensen, middelen, kennis en geld heb je nodig?'],
    helpText: ['Focus on what is essential to deliver your offer and serve your customers.', 'Richt je op wat je echt nodig hebt om je aanbod te leveren en klanten te helpen.'],
  },
  '4:customer-acquisition': {
    question: ['How will you reach and win your first customers?', 'Hoe bereik je je eerste klanten en overtuig je hen?'],
    placeholder: ['Describe where you will find them, how you will contact them, and what you will offer.', 'Beschrijf waar je hen vindt, hoe je contact legt en wat je aanbiedt.'],
    helpText: ['Be specific about your actions and how you will check whether they work.', 'Wees concreet over je acties en hoe je controleert of ze werken.'],
  },
  '5:pct-s1-3': {
    question: ['What main benefit or promise did you explain to people?', 'Welk belangrijkste voordeel of welke belofte heb je aan mensen uitgelegd?'],
    placeholder: ['The single benefit or promise you led with.', 'Het belangrijkste voordeel of de belofte waarmee je begon.'],
  },
  '6:bd-s1-2': {
    question: ['What is the clearest reason customers choose you?', 'Wat is de duidelijkste reden waarom klanten jou kiezen?'],
    placeholder: ['Explain the main benefit of your offer for your customers.', 'Beschrijf het belangrijkste voordeel van jouw aanbod voor je klanten.'],
  },
  '6:bd-s1-4': {
    question: ['What makes your offer different and difficult to copy?', 'Wat maakt jouw aanbod anders en lastig na te maken?'],
    placeholder: ['Describe the advantage another business could not easily reproduce.', 'Beschrijf welk voordeel een andere onderneming niet eenvoudig kan overnemen.'],
  },
  '6:bd-s2-1': {
    question: ['How does money come into your business?', 'Hoe komt er geld binnen bij je onderneming?'],
    placeholder: ['For example, subscriptions, a fee per transaction, product sales, or payment for services.', 'Bijvoorbeeld via abonnementen, een bedrag per transactie, productverkoop of betaling voor diensten.'],
  },
  '6:bd-s2-4': {
    question: ['How long can you keep operating, and how will you fund the next stage?', 'Hoelang kun je blijven werken en hoe financier je de volgende stap?'],
    placeholder: ['Describe your available funds, how long they will last, and your next funding plans.', 'Beschrijf je beschikbare geld, hoelang je daarmee vooruit kunt en je verdere financieringsplan.'],
  },
  '6:bd-s3-2': {
    question: ['Where and how will you reach potential customers?', 'Waar en hoe bereik je mogelijke klanten?'],
    placeholder: ['Choose places and ways to make contact that match your customers.', 'Kies plekken en manieren om contact te leggen die passen bij jouw klanten.'],
  },
  '6:bd-s3-4': {
    question: ['Which partners will help you reach your first customers?', 'Welke partners helpen je om je eerste klanten te bereiken?'],
    placeholder: ['For example, suppliers, distributors, or people who can refer customers.', 'Bijvoorbeeld leveranciers, verkopers of mensen die klanten kunnen doorverwijzen.'],
  },
  '6:bd-s5-2': {
    question: ['What will you do to reduce or keep track of these risks?', 'Wat ga je doen om deze risico’s te verkleinen of te volgen?'],
    placeholder: ['List concrete actions for each of your main risks.', 'Noem concrete acties voor elk van je belangrijkste risico’s.'],
  },
  '7:pt-s1-1': {
    question: ['What have people actually done in response to your offer so far?', 'Wat hebben mensen tot nu toe daadwerkelijk gedaan naar aanleiding van je aanbod?'],
    options: { none: { description: ['No responses or commitments to report yet.', 'Nog geen reacties of toezeggingen om te melden.'] } },
  },
  '7:pt-s1-2': {
    question: ['How many responses or commitments of the type you selected do you have?', 'Hoeveel reacties of toezeggingen van het gekozen type heb je?'],
    helpText: ['Enter the number of customers, users, agreements, or other responses matching your previous answer.', 'Vul het aantal klanten, gebruikers, afspraken of andere reacties in dat past bij je vorige antwoord.'],
  },
  '7:pt-s2-2': {
    question: ['How many became a customer, user, or committed partner?', 'Hoeveel van hen werden klant, gebruiker of betrokken partner?'],
  },
})

const pairText = (pair, locale) => pair?.[locale === 'nl' ? 1 : 0]

export function assessmentSectionTitle(phaseNumber, section, locale) {
  return pairText(SECTION_PRESENTATION[phaseNumber]?.[section.id], locale) || section.title
}

/** No mutation and no semantic fields accepted from the copy registry. */
export function assessmentQuestionPresentation(phaseNumber, question, locale) {
  if (!question) return question
  const copy = QUESTION_PRESENTATION[`${phaseNumber}:${question.id}`]
  if (!copy) return question
  const displayed = { ...question }
  for (const field of ['question', 'description', 'placeholder', 'helpText']) {
    if (copy[field]) displayed[field] = pairText(copy[field], locale)
  }
  if (copy.options && question.options) {
    displayed.options = question.options.map(option => {
      const optionCopy = copy.options[option.value]
      if (!optionCopy) return option
      const displayedOption = { ...option }
      for (const field of ['label', 'description']) {
        if (optionCopy[field]) displayedOption[field] = pairText(optionCopy[field], locale)
      }
      return displayedOption
    })
  }
  return displayed
}

const PROFILE_LABELS = {
  beginner_entrepreneur: ['First-time founder', 'Beginnende ondernemer'],
  experienced_professional: ['Experienced professional', 'Ervaren professional'],
  serial_entrepreneur: ['Experienced founder', 'Ervaren ondernemer'],
  industry_specialist: ['Industry specialist', 'Sectorspecialist'],
  creative_innovator: ['Creative problem-solver', 'Creatieve probleemoplosser'],
}

export function profilePresentation(profileType, confidence, locale) {
  return {
    label: pairText(PROFILE_LABELS[profileType], locale) || (locale === 'nl' ? 'Persoonlijke begeleiding' : 'Personalized guidance'),
    // The source uses rule-based confidence values, not a validated probability.
    score: Number.isFinite(confidence) && confidence >= 0.7 && confidence <= 1 ? Math.round(confidence * 100) : null,
  }
}
