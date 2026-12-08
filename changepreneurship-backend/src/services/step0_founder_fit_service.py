"""Step 0 — Entrepreneurial Readiness & Founder Fit Service.

Provides an honest, structured Step 0 pre-assessment ("Is iemand in staat
om ondernemer te zijn?" / "Are you ready to be an entrepreneur?") across 8
behavioral dimensions, persisted inside VentureTreeEngine profile_context
and propagated into CKPG v3.0 & AIContextBuilder.
"""
from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any, Dict, List, Optional, Tuple

from src.services.venture_tree_engine import VentureTreeEngine, _sanitize_pulse_note


STEP0_DIMENSIONS: Tuple[Dict[str, Any], ...] = (
    {
        'id': 'uncertainty_tolerance',
        'title_nl': 'Omgaan met onzekerheid & risico',
        'title_en': 'Navigating uncertainty & risk',
        'question_nl': 'Hoe goed blijf je functioneren en kiezen als uitkomsten nog onzeker zijn?',
        'question_en': 'How well do you function and decide when outcomes are still uncertain?',
        'low_nl': 'Onzekerheid verlamt mij snel',
        'low_en': 'Uncertainty stalls me quickly',
        'high_nl': 'Ik neem berekende stappen ondanks onzekerheid',
        'high_en': 'I take measured steps despite uncertainty',
    },
    {
        'id': 'self_discipline',
        'title_nl': 'Zelfdiscipline & eigenaarschap',
        'title_en': 'Self-discipline & ownership',
        'question_nl': 'Lukt het je om zelfstandig ritme en opvolging vast te houden zonder baas of deadlines van buitenaf?',
        'question_en': 'Can you sustain weekly momentum without an external manager or fixed deadlines?',
        'low_nl': 'Ik heb externe sturing nodig om door te pakken',
        'low_en': 'I rely heavily on external structure',
        'high_nl': 'Ik plan, voer uit en rond af op eigen initiatief',
        'high_en': 'I plan, execute, and finish reliably on my own',
    },
    {
        'id': 'resilience_rejection',
        'title_nl': 'Veerkracht & omgaan met afwijzing',
        'title_en': 'Resilience & handling rejection',
        'question_nl': 'Hoe reageer je als potentiële klanten, partners of testen "nee" zeggen?',
        'question_en': 'How do you respond when prospects, partners, or early tests say "no"?',
        'low_nl': 'Afwijzing haalt mijn motivatie langdurig onderuit',
        'low_en': 'Rejection drains my momentum for days/weeks',
        'high_nl': 'Ik zie "nee" als waardevolle feedback en stuur bij',
        'high_en': 'I treat "no" as data and adapt without taking it personally',
    },
    {
        'id': 'decision_autonomy',
        'title_nl': 'Besluitvaardigheid met beperkte info',
        'title_en': 'Deciding with incomplete information',
        'question_nl': 'Durf je knopen door te hakken als maar 60–70% van de informatie beschikbaar is?',
        'question_en': 'Can you commit to a reversible decision when only 60–70% of facts are clear?',
        'low_nl': 'Ik blijf eindeloos informatie verzamelen',
        'low_en': 'I get stuck researching before acting',
        'high_nl': 'Ik kies de beste toetsbare stap en leer uit resultaat',
        'high_en': 'I pick the smallest testable bet and learn quickly',
    },
    {
        'id': 'customer_outreach_comfort',
        'title_nl': 'Klantgesprekken & verkoopbereidheid',
        'title_en': 'Customer outreach & sales comfort',
        'question_nl': 'Ben je bereid om actief op onbekenden af te stappen, te vragen en je aanbod te verkopen?',
        'question_en': 'Are you willing to proactively talk to strangers, ask hard questions, and sell?',
        'low_nl': 'Ik stel klant- en verkoopcontact liefst uit',
        'low_en': 'I avoid reaching out or asking people to pay',
        'high_nl': 'Ik ga actief gesprekken aan en vraag om concrete toezegging',
        'high_en': 'I initiate real buyer conversations and ask for commitment',
    },
    {
        'id': 'learning_adaptability',
        'title_nl': 'Leer- & aanpassingsvermogen',
        'title_en': 'Learning speed & adaptability',
        'question_nl': 'Hoe snel leer je nieuwe vaardigheden of pas je je plan aan bij nieuw bewijs?',
        'question_en': 'How quickly do you pick up unfamiliar skills or pivot when evidence disagrees?',
        'low_nl': 'Nieuwe rollen oppakken voelt als een te hoge drempel',
        'low_en': 'Learning unfamiliar roles feels overwhelming right now',
        'high_nl': 'Ik leer al doende bij en stel plannen bij op feiten',
        'high_en': 'I learn rapidly by doing and update plans on facts',
    },
    {
        'id': 'energy_stress_capacity',
        'title_nl': 'Energie, stressbestendigheid & balans',
        'title_en': 'Energy, stress capacity & balance',
        'question_nl': 'Heb je mentaal en fysiek genoeg ruimte om druk en tegenslag op te vangen?',
        'question_en': 'Do you currently have the mental and physical headroom for startup pressure?',
        'low_nl': 'Mijn energie of druk zit al tegen de grens',
        'low_en': 'My stress/energy load is already stretched thin',
        'high_nl': 'Ik heb stabiele energie en gezonde herstelruimte',
        'high_en': 'I have steady energy and healthy recovery space',
    },
    {
        'id': 'social_support_alignment',
        'title_nl': 'Draagvlak vanuit omgeving & thuissituatie',
        'title_en': 'Personal support & household alignment',
        'question_nl': 'Staat je omgeving (partner/gezin/netwerk) realistisch achter de tijd en focus die dit vraagt?',
        'question_en': 'Are your key people (partner, family, network) realistically aligned with this commitment?',
        'low_nl': 'Er is weinig begrip of steun voor dit pad',
        'low_en': 'High friction or lack of alignment at home/around me',
        'high_nl': 'Er zijn duidelijke afspraken en steun rond mijn plannen',
        'high_en': 'Clear agreements and steady support around my effort',
    },
)

STEP0_DIMENSION_IDS = {d['id'] for d in STEP0_DIMENSIONS}
_DIM_BY_ID = {d['id']: d for d in STEP0_DIMENSIONS}


def _evaluate_founder_fit(answers: Dict[str, int], reflection: str) -> Dict[str, Any]:
    total = sum(answers.values())
    max_total = len(STEP0_DIMENSIONS) * 5
    score = round((total / max_total) * 100)

    ranked = sorted(
        STEP0_DIMENSIONS,
        key=lambda d: (-answers[d['id']], d['id']),
    )
    strongest_traits = [
        {
            'id': d['id'],
            'score': answers[d['id']],
            'title_nl': d['title_nl'],
            'title_en': d['title_en'],
        }
        for d in ranked[:3]
        if answers[d['id']] >= 4
    ]
    growth_areas = [
        {
            'id': d['id'],
            'score': answers[d['id']],
            'title_nl': d['title_nl'],
            'title_en': d['title_en'],
        }
        for d in sorted(STEP0_DIMENSIONS, key=lambda item: (answers[item['id']], item['id']))
        if answers[d['id']] <= 2
    ]

    low_energy_or_support = (
        answers.get('energy_stress_capacity', 3) <= 2
        or answers.get('social_support_alignment', 3) <= 2
    )
    if score >= 74 and len(growth_areas) == 0:
        tier = 'READY_TO_BUILD'
        headline_nl = 'Sterke ondernemersbasis — je bent klaar om gericht te bouwen'
        headline_en = 'Strong founder readiness — you are ready to build purposefully'
        summary_nl = 'Je profiel laat stabiele draagkracht zien op eigenaarschap, klantgerichtheid en omgaan met onzekerheid.'
        summary_en = 'Your ratings show steady capacity across ownership, customer outreach, and handling uncertainty.'
    elif score >= 52 and not low_energy_or_support:
        tier = 'BUILD_WITH_GUARDRAILS'
        headline_nl = 'Kansrijke start met gerichte aandachtspunten'
        headline_en = 'Viable foundation with targeted guardrails'
        summary_nl = 'Je kunt starten, mits je jouw lagere dimensies (<= 2/5) actief opvangt met kleine, veilige stappen of een partner.'
        summary_en = 'You can start building now, provided you pair lower-scoring dimensions (<= 2/5) with lean guardrails or support.'
    else:
        tier = 'STRENGTHEN_FOUNDATION_FIRST'
        headline_nl = 'Versterk eerst je persoonlijke basis voordat je zwaar committeert'
        headline_en = 'Strengthen your personal foundation before heavy commitment'
        summary_nl = 'Meerdere draagkracht- of drukfactoren scoren laag. Klein parttime experimenteren of eerst rust/steun organiseren voorkomt overbelasting.'
        summary_en = 'Key capacity, outreach, or stress dimensions scored low. Lean part-time testing or stabilizing headroom first prevents burnout.'

    recs_nl: List[str] = []
    recs_en: List[str] = []
    for g in growth_areas[:3]:
        gid = g['id']
        if gid == 'customer_outreach_comfort':
            recs_nl.append('Begin met 3 verkennende luistergesprekken (zonder direct te verkopen) om drempelvrees af te bouwen.')
            recs_en.append('Start with 3 low-pressure listening interviews before pitching so outreach becomes natural.')
        elif gid == 'uncertainty_tolerance' or gid == 'decision_autonomy':
            recs_nl.append('Gebruik wekelijkse omkeerbare micro-experimenten met een vast budgetplafond in plaats van grote sprongen.')
            recs_en.append('Use small, reversible weekly experiments with a hard budget cap instead of big irreversible commitments.')
        elif gid == 'energy_stress_capacity':
            recs_nl.append('Beperk starturen strak (max. haalbaar ritme naast rust) en vermijd parallelle zware trajecten.')
            recs_en.append('Cap weekly build hours and keep recovery buffers protected before adding venture stress.')
        elif gid == 'social_support_alignment':
            recs_nl.append('Bespreek concreet tijd- en budgetplafond met je naasten vóór je vaste uren inplant.')
            recs_en.append('Agree on clear time and money boundaries with your household before locking weekly hours.')
        elif gid == 'self_discipline':
            recs_nl.append('Plan vaste wekelijkse blokken en zoek een buddy of mentor voor ritme en opvolging.')
            recs_en.append('Set fixed weekly build blocks and add a mentor or peer check-in for external cadence.')
        else:
            recs_nl.append(f"Versterk '{g['title_nl']}' met een concrete eerste leeractie van max. 2 uur deze week.")
            recs_en.append(f"Strengthen '{g['title_en']}' via one focused 2-hour learning action this week.")

    if not recs_nl:
        recs_nl.append('Houd dit tempo scherp: toets iedere nieuwe aanname binnen 14 dagen met echt klantgedrag.')
        recs_en.append('Maintain discipline: verify each major new assumption with real buyer behavior within 14 days.')

    return {
        'completed': True,
        'score': score,
        'tier': tier,
        'headline_nl': headline_nl,
        'headline_en': headline_en,
        'summary_nl': summary_nl,
        'summary_en': summary_en,
        'answers': answers,
        'reflection': reflection,
        'strongest_traits': strongest_traits,
        'growth_areas': growth_areas,
        'recommendations_nl': recs_nl,
        'recommendations_en': recs_en,
        'assessed_at': datetime.now(timezone.utc).isoformat(),
    }


class Step0FounderFitService:
    """Honest Step 0 persistence & evaluation (does not fabricate unassessed state)."""

    def __init__(self) -> None:
        self._tree_engine = VentureTreeEngine()

    def get_founder_fit(self, user_id: int, venture_id: Optional[int] = None) -> Dict[str, Any]:
        tree = self._tree_engine.evaluate(user_id, venture_id=venture_id)
        saved = (tree.get('profile_context') or {}).get('step0_founder_fit')
        if not isinstance(saved, dict) or not saved.get('completed'):
            return {
                'completed': False,
                'score': None,
                'tier': None,
                'headline_nl': 'Nog niet ingevuld',
                'headline_en': 'Not assessed yet',
                'summary_nl': 'Onderzoek eerst eerlijk in 8 korte vragen of ondernemen en de bijbehorende druk nu bij je passen.',
                'summary_en': 'Honestly check across 8 short dimensions whether entrepreneurship and its demands fit you right now.',
                'answers': {},
                'reflection': '',
                'strongest_traits': [],
                'growth_areas': [],
                'recommendations_nl': [],
                'recommendations_en': [],
                'dimensions': list(STEP0_DIMENSIONS),
            }
        return {
            **saved,
            'dimensions': list(STEP0_DIMENSIONS),
        }

    def save_founder_fit(
        self,
        user_id: int,
        payload: Dict[str, Any],
        venture_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        if not isinstance(payload, dict):
            raise ValueError('Payload must be a JSON object.')
        raw_answers = payload.get('answers')
        if not isinstance(raw_answers, dict):
            raise ValueError('answers object is required.')

        normalized: Dict[str, int] = {}
        missing = []
        for dim in STEP0_DIMENSIONS:
            did = dim['id']
            val = raw_answers.get(did)
            if isinstance(val, bool) or val is None:
                missing.append(did)
                continue
            try:
                num = int(val)
            except (TypeError, ValueError):
                raise ValueError(f'Dimension {did} rating must be an integer between 1 and 5.')
            if num < 1 or num > 5:
                raise ValueError(f'Dimension {did} rating must be between 1 and 5.')
            normalized[did] = num

        if missing:
            raise ValueError(f'Please answer all 8 dimensions before saving (missing: {", ".join(missing)}).')

        reflection_raw = str(payload.get('reflection') or '').strip()
        # Reuse existing GDPR Art. 9 sanitization guard (rejects medical/religious/biometric etc.)
        reflection = _sanitize_pulse_note(re.sub(r'\s+', ' ', reflection_raw)) if reflection_raw else ''

        evaluated = _evaluate_founder_fit(normalized, reflection)
        self._tree_engine.save_profile_context(
            user_id,
            {'step0_founder_fit': evaluated},
            venture_id=venture_id,
        )
        return {
            **evaluated,
            'dimensions': list(STEP0_DIMENSIONS),
        }


step0_founder_fit_service = Step0FounderFitService()
