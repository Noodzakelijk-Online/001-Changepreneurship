"""Active Answer Clarification & Writing Coach Service.

Helps founders who feel stuck or write vague answers turn rough thoughts
into clear, specific, testable answers across Step 0 and Phases 1-7 without
ever fabricating evidence, interviews, or revenue claims.
"""
from __future__ import annotations

import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

_VAGUE_TERMS = (
    'everyone',
    'anybody',
    'anyone',
    'people',
    'users',
    'businesses',
    'companies',
    'something',
    'platform',
    'solution',
    'better',
    'nice',
    'good',
    'iedereen',
    'mensen',
    'bedrijven',
    'gebruikers',
    'iets',
    'beter',
    'goed',
    'oplossing',
)

_SPECIFICITY_MARKERS = (
    'because',
    'omdat',
    'zodat',
    'when',
    'wanneer',
    'hours',
    'uur',
    'uren',
    'week',
    'maand',
    'month',
    'euro',
    'eur',
    '€',
    '$',
    '%',
    'instead of',
    'in plaats van',
    'manual',
    'handmatig',
    'without',
    'zonder',
    'save',
    'bespaar',
    'clinic',
    'praktijk',
    'freelanc',
    'zzp',
    'shop',
    'winkel',
)

_OUTCOME_WORDS = (
    'save',
    'reduce',
    'automate',
    'prevent',
    'faster',
    'bespar',
    'verminder',
    'voorkom',
    'automatis',
    'sneller',
    'makkelijker',
    'clear',
    'duidelijk',
    'zonder',
    'without',
)

_PAIN_WORDS = (
    'waste',
    'lose',
    'struggle',
    'slow',
    'error',
    'cost',
    'pain',
    'afraid',
    'risk',
    'verlies',
    'fout',
    'traag',
    'lastig',
    'moeilijk',
    'kosten',
    'tijdrovend',
    'bang',
    'risico',
)


def _prompt(
    pid: str,
    label_nl: str,
    label_en: str,
    ph_nl: str,
    ph_en: str,
    chips_nl: List[str],
    chips_en: List[str],
) -> Dict[str, Any]:
    return {
        'id': pid,
        'label_nl': label_nl,
        'label_en': label_en,
        'placeholder_nl': ph_nl,
        'placeholder_en': ph_en,
        'example_chips_nl': chips_nl,
        'example_chips_en': chips_en,
    }


def _clarifier_prompts_for(question_id: str) -> List[Dict[str, Any]]:
    qid = (question_id or '').lower()
    if qid in ('idea_description', 'problem-experiences', 'problem-observation', 'idea'):
        return [
            _prompt(
                'who',
                'Wie loopt hier tegenaan?',
                'Who runs into this problem?',
                'Bijv. zelfstandige fysiotherapeuten of kleine webshops',
                'E.g. solo physical therapists or small online shops',
                ['Zelfstandige professionals (zzp)', 'Kleine mkb-teams (2-15 pers.)', 'Online verkopers / webshops'],
                ['Solo freelancers / consultants', 'Small clinic or studio owners', 'Independent e-commerce sellers'],
            ),
            _prompt(
                'pain',
                'Wat gaat er nu mis of kost te veel tijd/geld?',
                'What currently breaks or wastes time/money?',
                'Bijv. wekelijks 6 uur handmatige administratie en fouten',
                'E.g. 6 hours a week of manual invoice chasing and errors',
                ['Te veel handmatig repeterend werk', 'Hoge foutkans of vertraging', 'Onduidelijk overzicht van kosten/tijd'],
                ['Hours of manual repetitive work', 'Frequent errors or delays', 'No clear overview of time or cash'],
            ),
            _prompt(
                'outcome',
                'Wat is anders als jouw idee werkt?',
                'What concretely improves when it works?',
                'Bijv. automatisch binnen 10 minuten afgehandeld zonder gedoe',
                'E.g. handled in 10 minutes automatically without spreadsheets',
                ['Bespaart wekelijks meerdere uren', 'Voorkomt kostbare fouten', 'Geeft direct rust en overzicht'],
                ['Saves several hours every week', 'Prevents costly mistakes', 'Delivers immediate clarity and speed'],
            ),
        ]
    if qid in ('target_user_description', 'primary-persona', 'target-customer', 'target-segments', 'target_user'):
        return [
            _prompt(
                'role',
                'Wat is hun exacte rol of situatie?',
                'What is their exact role or daily situation?',
                'Bijv. eigenaar van een tandartspraktijk of freelance ontwerper',
                'E.g. owner of a dental practice or solo freelance designer',
                ['Eigenaar-uitvoerder (1-5 medewerkers)', 'Zelfstandig specialist (B2B)', 'Consument in een specifieke levensfase'],
                ['Hands-on owner (1-5 staff)', 'Independent B2B specialist', 'Consumer in a specific life stage'],
            ),
            _prompt(
                'boundary',
                'Welke afbakening maakt de groep kleiner en scherper?',
                'What narrows this group down so it is not "everyone"?',
                'Bijv. in Nederland/EU, minstens 10 facturen per maand',
                'E.g. handling 20+ client orders per month without dedicated ops staff',
                ['Geen eigen financiële/IT-afdeling', 'Minimaal 10 terugkerende opdrachten/mnd', 'Actief in één specifieke sector'],
                ['No dedicated finance or IT team', 'At least 10 recurring jobs/month', 'Focused on one narrow sector'],
            ),
            _prompt(
                'trigger',
                'Wanneer zoeken zij nú naar een oplossing?',
                'What moment triggers them to look for help right now?',
                'Bijv. vlak na een gemiste deadline of belastingcontrole',
                'E.g. right after a missed deadline, compliance notice, or peak season',
                ['Na fouten of stress tijdens drukke weken', 'Wanneer handmatig werk niet meer schaalt', 'Bij groei of nieuwe wet-/regelgeving'],
                ['After painful errors during busy weeks', 'When spreadsheets break under growth', 'New compliance or deadline pressure'],
            ),
        ]
    if qid in ('motivation_raw', 'entrepreneur_reflection', 'motivation'):
        return [
            _prompt(
                'driver',
                'Waarom raakt dit jou persoonlijk?',
                'Why does this matter to you personally?',
                'Bijv. zelf ervaren in vorig werk of verlangen naar autonomie',
                'E.g. saw this problem firsthand / want to build something durable',
                ['Zelf vaak tegenaan gelopen', 'Ik wil eigen autonomie en vakmanschap bouwen', 'Ik wil dit probleem structureel beter oplossen'],
                ['Experienced this pain firsthand', 'Building autonomy and lasting craft', 'Committed to fixing an overlooked problem'],
            ),
            _prompt(
                'horizon',
                'Wat hoop je over 6–12 maanden bereikt of geleerd te hebben?',
                'What do you want to achieve or learn in 6–12 months?',
                'Bijv. eerste 5 betalende klanten zonder mijn financiële basis op het spel te zetten',
                'E.g. validate my first 5 paying customers without risking household stability',
                ['Eerste echte betalende testklanten', 'Duidelijk bewijs of het idee klopt', 'Stabiele routine naast huidige verplichtingen'],
                ['First real paying test customers', 'Honest proof whether this works', 'Sustainable routine alongside commitments'],
            ),
            _prompt(
                'guardrail',
                'Waar wil je voor waken bij jezelf?',
                'What personal boundary or pitfall do you want to protect?',
                'Bijv. niet te lang doorbouwen in stilte of mijn energie bewaken',
                'E.g. avoid building silently without talking to customers or burning out',
                ['Niet maanden bouwen zonder klantcontact', 'Financiële en mentale buffer bewaken', 'Sneller durven kiezen en loslaten'],
                ['Do not build for months without talking to buyers', 'Protect financial and energy buffer', 'Make clearer go/no-go calls sooner'],
            ),
        ]
    if qid in ('primary_fear', 'fears'):
        return [
            _prompt(
                'risk',
                'Welk scenario baart je de meeste zorgen?',
                'Which specific scenario worries you most?',
                'Bijv. maanden bouwen terwijl niemand bereid is te betalen',
                'E.g. spending months building something nobody pays for',
                ['Bouwen zonder betalende vraag', 'Financiële krapte of vaste lasten', 'Afwijzing of gebrek aan kennis/tijd'],
                ['Building something nobody buys', 'Running short on cash or runway', 'Rejection, visibility, or limited time'],
            ),
            _prompt(
                'consequence',
                'Wat zou er echt gebeuren als dit misgaat in de eerste 90 dagen?',
                'What would actually happen in the first 90 days if this happened?',
                'Bijv. €1.500 en 80 uur kwijt maar wel geleerd wat niet werkt',
                'E.g. losing €1,000 and 80 hours, while keeping my core income safe',
                ['Beperkt financieel verlies als ik klein test', 'Kost vooral tijd en vertrouwen', 'Impact op gezin/vaste verplichtingen'],
                ['Small financial loss if tested lean', 'Mainly lost time and momentum', 'Pressure on household commitments'],
            ),
            _prompt(
                'guardrail',
                'Welke kleine spelregel maakt dat risico vandaag al kleiner?',
                'What small rule lowers this risk starting this week?',
                'Bijv. pas bouwen na 5 serieuze klantgesprekken of een betaalde pilot',
                'E.g. validate with 5 customer calls and a pre-order before coding',
                ['Eerst 5 echte gesprekken vóór bouwen', 'Budgetplafond en vaste uren afspreken', 'Beginnen met handmatige pilot'],
                ['5 real customer calls before building', 'Strict budget cap and fixed hours', 'Start with a manual concierge pilot'],
            ),
        ]
    if qid in ('value_proposition', 'unique-selling-proposition', 'competitive-advantage'):
        return [
            _prompt(
                'gain',
                'Welk meetbaar resultaat krijgt de klant?',
                'What measurable result does the customer get?',
                'Bijv. van 8 uur/maand terug naar 20 minuten, zonder fouten',
                'E.g. cuts monthly admin from 8 hours to 20 minutes with zero manual re-entry',
                ['Tijdwinst in uren per week', 'Minder fouten of boetes', 'Sneller omzet of betere kwaliteit'],
                ['Hours saved per week', 'Fewer errors or compliance risks', 'Faster output at lower cost'],
            ),
            _prompt(
                'alternative',
                'Hoe lossen ze het vandaag (slecht) op?',
                'How do they solve it today (status quo)?',
                'Bijv. losse Excel-sheets en e-mails of een duur bureau',
                'E.g. messy spreadsheets, email threads, or an expensive agency',
                ['Handmatig met Excel / e-mail', 'Dure, trage traditionele software', 'Niets doen en tijd verliezen'],
                ['Manual spreadsheets and emails', 'Expensive bloated legacy software', 'Doing nothing and absorbing losses'],
            ),
            _prompt(
                'mechanism',
                'Waarom werkt jouw aanpak merkbaar beter?',
                'Why does your approach work noticeably better?',
                'Bijv. direct toegespitst op één sector zonder complexe setup',
                'E.g. built for one workflow with 5-minute setup instead of generic configuration',
                ['Specifiek voor één niche ingericht', 'Direct toepasbaar zonder technische kennis', 'Vaste prijs en snelle start'],
                ['Tailored to one specific workflow', 'Works out of the box with no setup friction', 'Clear pricing and faster turnaround'],
            ),
        ]
    if qid == 'first_use_case':
        return [
            _prompt(
                'actor',
                'Wie opent het als eerste en wanneer?',
                'Who starts the very first session and when?',
                'Bijv. de praktijkmanager op vrijdagochtend tijdens factuurcontrole',
                'E.g. a solo therapist on Friday afternoon reviewing unpaid sessions',
                ['De ondernemer zelf aan het eind van de week', 'Een klant die een aanvraag indient', 'Een teamlid voor dagelijkse check'],
                ['The founder/owner during weekly review', 'A buyer submitting their first request', 'An operator running a daily check'],
            ),
            _prompt(
                'action',
                'Welke 1-2 handelingen voert diegene uit?',
                'What 1–2 concrete steps do they perform?',
                'Bijv. export uploaden -> openstaande afwijkingen markeren -> herinnering sturen',
                'E.g. upload CSV export -> flag mismatches -> send reminder in one click',
                ['Invoer uploaden en automatisch controleren', 'Direct resultaat bekijken en exporteren', 'Één afgebakende beslissing nemen'],
                ['Upload input and run automatic check', 'Review output and export clean result', 'Complete one concrete decision'],
            ),
            _prompt(
                'done',
                'Wanneer is de eerste taak geslaagd?',
                'What confirms that first workflow succeeded?',
                'Bijv. volledige weekrekening klopt binnen 5 minuten zonder handwerk',
                'E.g. full weekly reconciliation finished in under 5 minutes without manual fixes',
                ['Klaar in < 10 minuten', 'Minder fouten dan handmatig', 'Direct bruikbaar resultaat voor klant'],
                ['Finished in under 10 minutes', 'Zero manual copy-paste', 'Immediately usable output'],
            ),
        ]
    if qid == 'falsification_criteria':
        return [
            _prompt(
                'test',
                'Welke kleine proef doe je als eerste?',
                'What small real-world test will you run first?',
                'Bijv. 8 doelklanten een klikbaar voorbeeld of pilot aanbieden',
                'E.g. pitch a 2-week paid pilot to 10 target buyers',
                ['5–10 verdiepende klantgesprekken', 'Eenvoudige landingspagina / pre-order aanbod', 'Handmatige test met 3 proefklanten'],
                ['5–10 problem discovery calls', 'Focused landing page / pre-order offer', 'Manual concierge pilot with 3 users'],
            ),
            _prompt(
                'threshold',
                'Welk minimumresultaat is nodig om door te gaan?',
                'What minimum signal counts as passing?',
                'Bijv. minstens 3 van 10 willen €49/mnd pilot betalen',
                'E.g. at least 3 of 10 commit time or pay for a small pilot',
                ['Minstens 3 concrete toezeggingen uit 10', 'Minimaal 1 betaalde pilot of aanbetaling', 'Herhaald gebruik door minstens 3 testers'],
                ['At least 3 firm commitments out of 10', 'At least 1 paid pilot or deposit', 'Repeat usage by 3+ testers'],
            ),
            _prompt(
                'kill',
                'Wanneer stop je of stuur je direct bij?',
                'What exact signal tells you to stop or pivot?',
                'Bijv. als na 10 gesprekken niemand er nu budget of tijd voor vrijmaakt',
                'E.g. if < 2 of 10 agree to a follow-up or pilot within 14 days',
                ['< 2 concrete vervolgstappen na 10 gesprekken', 'Mensen noemen het "leuk" maar betalen niets', 'Het probleem gebeurt te zelden (< 1x/kwartaal)'],
                ['< 2 follow-ups after 10 target conversations', 'Positive compliments but zero willingness to pay/commit', 'Problem occurs too rarely (< quarterly)'],
            ),
        ]
    # Generic fallback for any open question across Phases 2-7
    return [
        _prompt(
            'context',
            'Welk concreet voorbeeld, persoon of kanaal bedoel je?',
            'Which concrete person, channel, or example do you mean?',
            'Noem een specifieke groep, stap of situatie',
            'Name one specific group, channel, or real situation',
            ['Specifiek klantsegment', 'Concreet verkoop-/marketingkanaal', 'Afgebakend proces of kostenpost'],
            ['Specific customer group', 'Concrete acquisition channel', 'Specific workflow or cost line'],
        ),
        _prompt(
            'evidence',
            'Wat weet of zie je nu al (zonder te gokken)?',
            'What do you already observe or know today?',
            'Onderscheid feiten van aannames',
            'Separate what you know from what still needs testing',
            ['Gebaseerd op eigen praktijkervaring', 'Dit is nu nog een aanname om te testen', 'Concreet getal of randvoorwaarde'],
            ['Observed in real work', 'Still a hypothesis to verify', 'Concrete constraint or number'],
        ),
        _prompt(
            'next_action',
            'Wat maakt dit antwoord voor jou vandaag bruikbaar?',
            'What concrete decision or action follows from this?',
            'Bijv. dit testen in mijn volgende 5 klantgesprekken',
            'E.g. verify this pricing assumption in my next 5 interviews',
            ['Direct toetsen bij echte doelklanten', 'Vastleggen als meetbare stap', 'Kleiner en haalbaarder afbakenen'],
            ['Test directly with real buyers', 'Define a measurable milestone', 'Narrow scope to make it actionable'],
        ),
    ]


class AnswerCoachService:
    """Evaluates answer clarity and synthesizes grounded, user-approved drafts."""

    def coach_answer(
        self,
        user_id: int,
        *,
        phase_id: str,
        question_id: str,
        question_text: str = '',
        draft_text: str = '',
        locale: str = 'en',
        mode: str = 'analyze',
        clarifier_answers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        nl = str(locale or 'en').lower().startswith('nl')
        raw = str(draft_text or '').strip()
        clarifiers = {
            str(k): str(v or '').strip()
            for k, v in (clarifier_answers or {}).items()
            if str(v or '').strip()
        }

        upstream = self._load_safe_upstream(user_id)
        diag = self._evaluate_clarity(raw, question_id, nl)
        prompts = _clarifier_prompts_for(question_id)

        suggestions: List[Dict[str, Any]] = []
        source = 'deterministic_coach'
        if mode in ('clarify', 'polish') or raw or clarifiers:
            suggestions = self._synthesize_suggestions(
                question_id=question_id,
                question_text=question_text,
                draft_text=raw,
                clarifiers=clarifiers,
                upstream=upstream,
                nl=nl,
            )
            if mode == 'polish' and len(raw) >= 12:
                llm_suggestions = self._try_llm_polish(
                    user_id=user_id,
                    phase_id=phase_id,
                    question_id=question_id,
                    question_text=question_text,
                    draft_text=raw,
                    clarifiers=clarifiers,
                    nl=nl,
                )
                if llm_suggestions:
                    suggestions = llm_suggestions
                    source = 'ai_assisted_coach'

        return {
            'phase_id': phase_id,
            'question_id': question_id,
            'locale': 'nl' if nl else 'en',
            'mode': mode,
            'source': source,
            **diag,
            'clarifier_prompts': prompts,
            'suggestions': suggestions,
            'upstream_hints': upstream,
            'governance': {
                'label': 'DRAFT_SUGGESTION_USER_APPROVAL_REQUIRED',
                'auto_applied': False,
                'notice_nl': 'Voorstellen worden alleen overgenomen als jij op "Gebruik dit voorstel" klikt. Feiten en klantbewijs worden nooit verzonnen.',
                'notice_en': 'Suggestions are never applied automatically and never invent unverified customer evidence.',
            },
        }

    def _load_safe_upstream(self, user_id: int) -> Dict[str, str]:
        out: Dict[str, str] = {}
        try:
            from src.services.journey_dependency_graph_service import JourneyDependencyGraphService
            stages = JourneyDependencyGraphService()._load_stages(user_id)
            onb = (stages.get('onboarding') or {}).get('answers') or {}
            p1 = stages.get('phase_1') or {}
            p1_in = p1.get('inputs') or {}
            if onb.get('q_problem') or p1.get('idea_description') or p1_in.get('idea_description'):
                out['problem'] = str(p1.get('idea_description') or p1_in.get('idea_description') or onb.get('q_problem'))[:240]
            if onb.get('q_who') or p1.get('target_user_description') or p1_in.get('target_user_description'):
                out['target_user'] = str(p1.get('target_user_description') or p1_in.get('target_user_description') or onb.get('q_who'))[:240]
        except Exception:
            pass
        return out

    def _evaluate_clarity(self, text: str, question_id: str, nl: bool) -> Dict[str, Any]:
        lowered = text.lower()
        words = [w for w in re.split(r'\s+', text) if w]
        word_count = len(words)
        vague_hits = [term for term in _VAGUE_TERMS if re.search(rf'\b{re.escape(term)}\b', lowered)]
        specificity_hits = [m for m in _SPECIFICITY_MARKERS if m in lowered]
        has_outcome = any(w in lowered for w in _OUTCOME_WORDS)
        has_pain = any(w in lowered for w in _PAIN_WORDS)

        score = 0
        strengths: List[str] = []
        missing: List[str] = []

        if word_count == 0:
            score = 0
        elif word_count < 6:
            score = 22
        elif word_count < 14:
            score = 45
        elif word_count < 28:
            score = 65
        else:
            score = 76

        if specificity_hits:
            score += min(18, len(specificity_hits) * 6)
            strengths.append(
                'Concreet detail aanwezig (tijd, maatstaf of context).' if nl else 'Includes concrete detail (time, metric, or specific context).'
            )
        else:
            missing.append(
                'Voeg een concreet voorbeeld, doelgroep of tijds-/geldeffect toe.' if nl else 'Add a concrete user, example, or measurable time/cost effect.'
            )

        if has_outcome or has_pain:
            score += 10
            strengths.append(
                'Probleem of resultaat is herkenbaar benoemd.' if nl else 'Clearly names a real friction or tangible outcome.'
            )
        elif question_id not in ('primary_fear', 'motivation_raw', 'entrepreneur_reflection'):
            missing.append(
                'Benoem welk concreet probleem of resultaat dit oplevert.' if nl else 'State what concrete pain it removes or outcome it delivers.'
            )

        if vague_hits and len(specificity_hits) == 0:
            score -= 16
            missing.append(
                f"Vermijd vage woorden zoals '{vague_hits[0]}' zonder afbakening." if nl else f"Replace broad terms like '{vague_hits[0]}' with a narrower group or scenario."
            )

        score = max(0, min(100, score))
        if score < 35:
            level = 'stuck'
            tip = (
                'Geen zorgen als je nog zoekt — gebruik "Ik loop vast" hieronder voor 3 korte hulpvragen.'
                if nl else
                'Totally fine if it feels fuzzy — click "Help me clarify" below for 3 bite-sized prompts.'
            )
        elif score < 60:
            level = 'needs_focus'
            tip = (
                'Goed begin! Maak één element scherper (voor wie precies of welk concreet resultaat) met "Maak duidelijker".'
                if nl else
                'Good start! Narrow down one piece (who specifically or what measurable outcome) using "Sharpen my answer".'
            )
        elif score < 80:
            level = 'getting_clearer'
            tip = (
                'Heldere richting. Voeg desgewenst een concreet getal of eerste toetssignaal toe.'
                if nl else
                'Clear direction. Adding one concrete number or workflow detail makes it even stronger.'
            )
        else:
            level = 'clear_and_specific'
            tip = (
                'Sterk en concreet geformuleerd — goed bruikbaar voor verdere toetsing.'
                if nl else
                'Clear and specific — ready to guide your next steps.'
            )

        return {
            'clarity_score': score,
            'clarity_level': level,
            'word_count': word_count,
            'strengths': strengths,
            'missing_pieces': missing,
            'coaching_tip': tip,
        }

    def _synthesize_suggestions(
        self,
        *,
        question_id: str,
        question_text: str,
        draft_text: str,
        clarifiers: Dict[str, str],
        upstream: Dict[str, str],
        nl: bool,
    ) -> List[Dict[str, Any]]:
        qid = (question_id or '').lower()

        if clarifiers:
            concise, structured = self._build_from_clarifiers(qid, clarifiers, draft_text, upstream, nl)
        else:
            concise, structured = self._sharpen_existing_draft(qid, question_text, draft_text, upstream, nl)

        return [
            {
                'id': 'concise',
                'style': 'concise',
                'label_nl': 'Beknopt & scherp',
                'label_en': 'Concise & clear',
                'text': concise,
            },
            {
                'id': 'structured',
                'style': 'structured',
                'label_nl': 'Gestructureerd & compleet',
                'label_en': 'Structured & complete',
                'text': structured,
            },
        ]

    def _build_from_clarifiers(
        self,
        qid: str,
        clarifiers: Dict[str, str],
        draft_text: str,
        upstream: Dict[str, str],
        nl: bool,
    ) -> tuple[str, str]:
        vals = list(clarifiers.values())
        first = clarifiers.get('who') or clarifiers.get('role') or clarifiers.get('driver') or clarifiers.get('risk') or clarifiers.get('gain') or clarifiers.get('actor') or clarifiers.get('test') or clarifiers.get('context') or (vals[0] if vals else '')
        second = clarifiers.get('pain') or clarifiers.get('boundary') or clarifiers.get('horizon') or clarifiers.get('consequence') or clarifiers.get('alternative') or clarifiers.get('action') or clarifiers.get('threshold') or clarifiers.get('evidence') or (vals[1] if len(vals) > 1 else '')
        third = clarifiers.get('outcome') or clarifiers.get('trigger') or clarifiers.get('guardrail') or clarifiers.get('mechanism') or clarifiers.get('done') or clarifiers.get('kill') or clarifiers.get('next_action') or (vals[2] if len(vals) > 2 else '')

        if qid in ('idea_description', 'problem-experiences', 'problem-observation', 'idea'):
            who = first or upstream.get('target_user') or ('een specifieke doelgroep' if nl else 'a focused target group')
            pain = second or ('terugkerend handmatig werk en fouten' if nl else 'recurring manual work and errors')
            outcome = third or ('sneller en betrouwbaarder resultaat' if nl else 'a faster, more reliable outcome')
            if nl:
                concise = f"Voor {who} die worstelen met {pain}, zodat zij {outcome}."
                structured = f"Doelgroep: {who}\nKernprobleem: {pain}\nGewenst resultaat: {outcome}" + (f"\nOorspronkelijke notitie: {draft_text}" if draft_text else '')
            else:
                concise = f"Helping {who} solve {pain}, so they achieve {outcome}."
                structured = f"Target group: {who}\nCore problem: {pain}\nExpected outcome: {outcome}" + (f"\nInitial note: {draft_text}" if draft_text else '')
            return concise, structured

        if qid in ('target_user_description', 'primary-persona', 'target-customer', 'target-segments', 'target_user'):
            role = first or ('zelfstandige professionals' if nl else 'independent professionals')
            bound = second or ('binnen een duidelijke niche' if nl else 'with a clear operational focus')
            trig = third or ('zodra handmatig werk te veel tijd of fouten geeft' if nl else 'when manual processes break under workload')
            if nl:
                concise = f"{role} ({bound}) die nu vastlopen wanneer {trig}."
                structured = f"Rol / profiel: {role}\nAfbakening: {bound}\nUrgentie-trigger: {trig}"
            else:
                concise = f"{role} ({bound}) actively looking for relief when {trig}."
                structured = f"Role / profile: {role}\nNiche boundary: {bound}\nTrigger moment: {trig}"
            return concise, structured

        if qid in ('primary_fear', 'fears'):
            risk = first or ('bouwen zonder aantoonbare vraag' if nl else 'building without proven demand')
            impact = second or ('beperkt financieel verlies als ik klein test' if nl else 'limited downside if tested lean')
            guard = third or ('eerst 5 echte gesprekken voordat ik investeer' if nl else 'validate with 5 target buyers before heavy investment')
            if nl:
                concise = f"Mijn grootste zorg is {risk}; dat beperk ik door {guard}."
                structured = f"Belangrijkste risico: {risk}\nReële 90-dagen impact: {impact}\nBeschermende spelregel: {guard}"
            else:
                concise = f"My main concern is {risk}; to manage this, my rule is {guard}."
                structured = f"Primary risk: {risk}\nRealistic 90-day impact: {impact}\nGuardrail: {guard}"
            return concise, structured

        if qid == 'falsification_criteria':
            test = first or ('5 gerichte klantgesprekken' if nl else '5 focused target-customer calls')
            thresh = second or ('minimaal 3 concrete vervolgafspraken' if nl else 'at least 3 concrete pilot commitments')
            kill = third or ('als minder dan 2 personen nu tijd of budget vrijmaken' if nl else 'if fewer than 2 people commit time or budget now')
            if nl:
                concise = f"Ik test eerst met {test}. Doorgaan bij {thresh}; stoppen/bijsturen als {kill}."
                structured = f"Eerste proef: {test}\nMinimale drempel: {thresh}\nStop-/kantelsignaal: {kill}"
            else:
                concise = f"First test: {test}. Proceed if {thresh}; stop or pivot if {kill}."
                structured = f"First experiment: {test}\nPass threshold: {thresh}\nKill criterion: {kill}"
            return concise, structured

        # Motivation, USP, Use case, and general questions
        joined = [x for x in (first, second, third) if x]
        if nl:
            concise = ' — '.join(joined) + ('.' if joined and not joined[-1].endswith('.') else '')
            structured = '\n'.join(f"- {part}" for part in joined)
        else:
            concise = ' — '.join(joined) + ('.' if joined and not joined[-1].endswith('.') else '')
            structured = '\n'.join(f"- {part}" for part in joined)
        return concise, structured

    def _sharpen_existing_draft(
        self,
        qid: str,
        question_text: str,
        draft_text: str,
        upstream: Dict[str, str],
        nl: bool,
    ) -> tuple[str, str]:
        cleaned = re.sub(r'\s+', ' ', draft_text).strip().rstrip('.')
        if not cleaned:
            if nl:
                who = upstream.get('target_user') or '[specifieke doelgroep]'
                prob = upstream.get('problem') or '[concreet probleem]'
                return (
                    f"Voor {who}: helpt bij het oplossen van {prob} zodat [meetbaar resultaat] wordt bereikt.",
                    f"1. Doelgroep: {who}\n2. Probleem: {prob}\n3. Eerste concrete resultaat: [wat verandert merkbaar]",
                )
            who = upstream.get('target_user') or '[specific customer role]'
            prob = upstream.get('problem') or '[concrete recurring problem]'
            return (
                f"For {who}: solves {prob} so they achieve [measurable outcome].",
                f"1. Who: {who}\n2. Concrete problem: {prob}\n3. Measurable outcome: [time, cost, or error reduction]",
            )

        who_hint = upstream.get('target_user')
        if nl:
            if qid in ('idea_description', 'problem-experiences', 'idea'):
                concise = (
                    f"{cleaned}, specifiek gericht op {who_hint} om hun belangrijkste tijdsverlies of fouten concreet te verminderen."
                    if who_hint and who_hint.lower() not in cleaned.lower()
                    else f"{cleaned} — concreet gericht op [specifieke doelgroep], waarmee zij [meetbaar resultaat] behalen in plaats van de huidige handmatige aanpak."
                )
                structured = (
                    f"Kernidee: {cleaned}\n"
                    f"Voor wie: {who_hint or '[specifieke rol + afbakening]'}\n"
                    f"Bewijs nog te toetsen: [welk eerstvolgende klantgesprek bevestigt dit]"
                )
                return concise, structured
            concise = f"{cleaned} (concreet toegepast op [specifieke context/drempel] zonder niet-onderbouwde aannames)."
            structured = f"Kernantwoord: {cleaned}\nAfbakening / praktijkvoorbeeld: [concreet detail]\nVolgende toetsstap: [hoe jij dit controleert]"
            return concise, structured

        if qid in ('idea_description', 'problem-experiences', 'idea'):
            concise = (
                f"{cleaned}, focused specifically on {who_hint} to eliminate their main recurring time loss or manual errors."
                if who_hint and who_hint.lower() not in cleaned.lower()
                else f"{cleaned} — built specifically for [narrow user group], delivering [measurable time/cost outcome] compared to their manual workaround."
            )
            structured = (
                f"Core idea: {cleaned}\n"
                f"Specific user: {who_hint or '[role + narrow boundary]'}\n"
                f"Assumption to verify next: [what real buyer behavior confirms need]"
            )
            return concise, structured
        concise = f"{cleaned} (grounded in [specific context/threshold] as a testable hypothesis)."
        structured = f"Core point: {cleaned}\nConcrete detail: [example, constraint, or metric]\nNext check: [how to verify with real users]"
        return concise, structured

    def _try_llm_polish(
        self,
        *,
        user_id: int,
        phase_id: str,
        question_id: str,
        question_text: str,
        draft_text: str,
        clarifiers: Dict[str, str],
        nl: bool,
    ) -> Optional[List[Dict[str, Any]]]:
        try:
            has_key = any(os.getenv(k) for k in ('GROQ_API_KEY', 'GEMINI_API_KEY', 'MISTRAL_API_KEY', 'OPENAI_API_KEY'))
            if not has_key:
                return None
            from src.utils.operator_safety_stop import AI_PROVIDER, is_capability_stopped
            if is_capability_stopped(AI_PROVIDER):
                return None
            from src.models.data_consent_log import CATEGORY_AI_PROCESSING, CATEGORY_SENSITIVE, get_user_consent_status
            consent = get_user_consent_status(user_id)
            if not (consent.get(CATEGORY_AI_PROCESSING) and consent.get(CATEGORY_SENSITIVE)):
                return None

            from src.services.llm_client import LLMClient
            lang = 'Dutch' if nl else 'English'
            prompt = (
                f"Rewrite and clarify the founder's draft answer in {lang} so it is concrete, honest, and easy to understand.\n"
                f"STRICT RULES:\n"
                f"- Never invent customer interviews, revenue, percentages, or validation results.\n"
                f"- Preserve uncertainty truthfully.\n"
                f"- Return ONLY valid JSON: {{\"concise\": \"...\", \"structured\": \"...\"}}\n\n"
                f"Phase: {phase_id} | Question ({question_id}): {question_text}\n"
                f"Draft: {draft_text}\n"
                f"Clarifier notes: {json.dumps(clarifiers, ensure_ascii=False)}"
            )
            resp = LLMClient().chat(
                messages=[{'role': 'user', 'content': prompt}],
                max_tokens=450,
                temperature=0.3,
                user_id=user_id,
                purpose='answer_coach_polish',
            )
            content = (resp.get('content') if isinstance(resp, dict) else str(resp or '')).strip()
            match = re.search(r'\{[\s\S]*\}', content)
            if not match:
                return None
            parsed = json.loads(match.group(0))
            concise = str(parsed.get('concise') or '').strip()
            structured = str(parsed.get('structured') or '').strip()
            if not concise or not structured:
                return None
            return [
                {
                    'id': 'concise',
                    'style': 'concise',
                    'label_nl': 'Beknopt & scherp (AI-voorstel)',
                    'label_en': 'Concise & clear (AI suggestion)',
                    'text': concise[:1500],
                },
                {
                    'id': 'structured',
                    'style': 'structured',
                    'label_nl': 'Gestructureerd & compleet (AI-voorstel)',
                    'label_en': 'Structured & complete (AI suggestion)',
                    'text': structured[:2000],
                },
            ]
        except Exception as exc:
            logger.debug('[AnswerCoach] deterministic fallback used (%s)', type(exc).__name__)
            return None


answer_coach_service = AnswerCoachService()
