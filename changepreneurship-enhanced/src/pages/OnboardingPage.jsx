/** First-session intake: editable local answers, review, then confirmed server save. */
import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router';
import {
  ArrowLeft, ArrowRight, ArrowUpRight, AlertTriangle, Check, CheckCircle2, Brain,
  Lightbulb, TrendingUp, Users, Cloud, ChevronDown, Loader2,
  Target, Shield, Rocket,
} from 'lucide-react';
import { useAssessment } from '../contexts/AssessmentContext.jsx';
import { useAuth } from '../contexts/AuthContext.jsx';
import { useI18n } from '../contexts/I18nContext.jsx';
import apiService from '../services/api.js';
import { evaluateFoundationAnswers } from './onboardingClassification.js';
import { onboardingAnswerLabel, onboardingAnswersComplete, onboardingFallbackPath } from './onboardingGuidedState.js';
import UnsavedDraftGuard from '../components/layout/UnsavedDraftGuard.jsx';
import { trackFunnelEvent } from '../lib/funnelTelemetry.js';
import './onboardingGuided.css';

// ─── Constants ───────────────────────────────────────────────────────────────

const ONBOARDING_KEY = 'cp_onboarding_v1_done';
const PRESIGNUP_SNAPSHOT_KEY = 'cp_presignup_snapshot_v1';
const WEDGE_OUTREACH_DRAFT_KEY = 'cp_wedge_outreach_draft_v1';

const SECTOR_FAMILIES = Object.freeze([
  { id: 'local_services_trades', baseTier: 1, labelEn: 'Local services and trades', labelNl: 'Lokale diensten en vakwerk' },
  { id: 'professional_services_consulting', baseTier: 1, labelEn: 'Professional services and consulting', labelNl: 'Zakelijke dienstverlening en advies' },
  { id: 'software_saas_ai_automation', baseTier: 1, labelEn: 'Software, SaaS, AI and automation', labelNl: 'Software, SaaS, AI en automatisering' },
  { id: 'ecommerce_retail_consumer_products', baseTier: 1, labelEn: 'E-commerce, retail and consumer products', labelNl: 'E-commerce, retail en consumentenproducten' },
  { id: 'food_hospitality_catering', baseTier: 2, labelEn: 'Food, hospitality and catering', labelNl: 'Voeding, horeca en catering' },
  { id: 'education_training_learning', baseTier: 1, labelEn: 'Education, training and learning', labelNl: 'Onderwijs, training en leren' },
  { id: 'health_wellness_care', baseTier: 3, labelEn: 'Health, wellness, care and lifestyle support', labelNl: 'Zorg, gezondheid, welzijn en leefstijl' },
  { id: 'creative_media_culture_creator', baseTier: 1, labelEn: 'Creative industries, media, culture and creator economy', labelNl: 'Creatieve industrie, media, cultuur en makers' },
  { id: 'social_impact_nonprofit_civic', baseTier: 1, labelEn: 'Social impact, non-profit, civic and community ventures', labelNl: 'Maatschappelijke impact, non-profit en stichtingen' },
  { id: 'climate_sustainability_energy', baseTier: 2, labelEn: 'Climate, sustainability, energy and circular economy', labelNl: 'Klimaat, duurzaamheid, energie en circulaire economie' },
  { id: 'real_estate_housing_property', baseTier: 2, labelEn: 'Real estate, housing and property services', labelNl: 'Vastgoed, wonen en makelaardij' },
  { id: 'logistics_mobility_transportation', baseTier: 2, labelEn: 'Logistics, mobility and transportation', labelNl: 'Logistiek, mobiliteit en transport' },
  { id: 'manufacturing_hardware_products', baseTier: 2, labelEn: 'Manufacturing, hardware and physical products', labelNl: 'Maakindustrie, hardware en fysieke producten' },
  { id: 'deeptech_science_research_ip', baseTier: 4, labelEn: 'Deep-tech, science, research commercialization and IP', labelNl: 'Deep-tech, wetenschap, R&D en IE-commercialisatie' },
  { id: 'finance_insurance_accounting_fintech', baseTier: 3, labelEn: 'Finance, insurance, accounting and fintech', labelNl: 'Financiën, verzekeringen, accountancy en fintech' },
  { id: 'legal_compliance_governance', baseTier: 3, labelEn: 'Legal, compliance, governance and civic/legal-tech', labelNl: 'Juridisch, compliance, governance en legal-tech' },
  { id: 'hr_recruitment_work_career', baseTier: 2, labelEn: 'HR, recruitment, work and career services', labelNl: 'HR, werving, werk en loopbaandiensten' },
  { id: 'marketplaces_platforms_communities', baseTier: 2, labelEn: 'Marketplaces, platforms and communities', labelNl: 'Marktplaatsen, platformen en communities' },
  { id: 'tourism_travel_leisure_events', baseTier: 2, labelEn: 'Tourism, travel, leisure and events', labelNl: 'Toerisme, reizen, vrije tijd en evenementen' },
  { id: 'agriculture_food_systems_animals', baseTier: 2, labelEn: 'Agriculture, food systems, animals and land-based ventures', labelNl: 'Landbouw, voedselsystemen en dieren' },
  { id: 'government_public_institutional', baseTier: 3, labelEn: 'Government, public sector and institutional innovation', labelNl: 'Overheid, publieke sector en institutionele innovatie' },
  { id: 'import_export_wholesale_distribution', baseTier: 2, labelEn: 'Import/export, wholesale and distribution', labelNl: 'Import/export, groothandel en distributie' },
  { id: 'cybersecurity_privacy_trust', baseTier: 4, labelEn: 'Cybersecurity, privacy and trust infrastructure', labelNl: 'Cybersecurity, privacy en vertrouwensinfrastructuur' },
  { id: 'franchising_licensing_replication', baseTier: 2, labelEn: 'Franchising, licensing and replication models', labelNl: 'Franchise, licenties en replicatiemodellen' },
  { id: 'other_hybrid_unknown', baseTier: 2, labelEn: 'Other / hybrid / unknown sectors', labelNl: 'Overige / hybride / nog onbekende sectoren' },
]);

const PERSONA_CONSTRAINTS = Object.freeze([
  'side_hustle',
  'low_resource',
  'non_technical',
  'repeat_or_restart',
  'cross_cultural',
  'isolated',
  'team_venture',
  'caregiving_time_boxed',
  'career_switcher',
]);

const SPECIALIST_COMPLEXITY_SECTORS = new Set([
  'deeptech_science_research_ip',
  'cybersecurity_privacy_trust',
  'legal_compliance_governance',
  'government_public_institutional',
]);

function resolveSectorRiskPreview(sectorFamilyId, isRegulated = false) {
  const entry = SECTOR_FAMILIES.find(item => item.id === sectorFamilyId) || SECTOR_FAMILIES.find(item => item.id === 'other_hybrid_unknown');
  let tier = entry.baseTier;
  if (isRegulated) tier = Math.max(tier, 3);
  if (SPECIALIST_COMPLEXITY_SECTORS.has(entry.id)) tier = Math.max(tier, 4);
  const riskLevel = tier >= 4 ? 'SPECIALIST' : tier === 3 ? 'HIGH' : tier === 2 ? 'MODERATE' : 'LOW';
  return {
    sectorFamily: entry.id,
    labelEn: entry.labelEn,
    labelNl: entry.labelNl,
    resolvedTier: tier,
    riskLevel,
    requiresProfessionalReview: tier >= 3,
  };
}

function buildPersonaPacingPreview({ startingPoint, answers, entityTrack, constraints, sectorPreview, nl }) {
  const hasTightRunway = ['none', 'underThreeMonths'].includes(answers?.q_runway) || constraints.includes('low_resource');
  const hasTightHours = ['none', 'underFiveHours', 'fiveToFifteenHours'].includes(answers?.q_time) || startingPoint === 'side_hustle' || constraints.includes('side_hustle') || constraints.includes('caregiving_time_boxed');
  if (sectorPreview.requiresProfessionalReview) {
    return nl
      ? `Tier ${sectorPreview.resolvedTier} (${sectorPreview.labelNl}) activeert naleving-eerst tempo: toets eerst wettelijke kaders en doe 1 verkennend gesprek vóór publieke claims.`
      : `Tier ${sectorPreview.resolvedTier} (${sectorPreview.labelEn}) triggers compliance-first pacing: verify regulatory boundaries and hold 1 discovery conversation before public claims.`;
  }
  if (hasTightRunway) {
    return nl
      ? 'Je financiële speelruimte is krap: start met 1 nul-kosten validatie-e-mail voordat je geld uitgeeft of vaste verplichtingen aangaat.'
      : 'Financial runway is tight: start with 1 zero-cost validation email before spending money or taking on fixed commitments.';
  }
  if (hasTightHours) {
    return nl
      ? 'Met beperkte weekuren blijven eerst alleen de 5 kernmodules open, zodat je in 15 minuten 1 echte validatiestap zet naast je andere werk.'
      : 'With limited weekly hours, only the 5 core modules stay active first so you can take 1 real validation step in 15 minutes alongside existing commitments.';
  }
  if (entityTrack === 'STICHTING') {
    return nl
      ? 'Stichtingstraject actief: toets eerst de maatschappelijke behoefte of subsidiefit met 1 gesprek vóór notariële statuten of ANBI-beleidsplan.'
      : 'Dutch foundation (stichting) track active: validate community need or funder alignment with 1 outreach before notary statuten or an ANBI beleidsplan.';
  }
  return nl
    ? 'Gericht starten: rond je check-up af, keur 1 validatie-e-mail goed en leg je eerste directe bewijs vast om de overige modules te openen.'
    : 'Focused wedge: finish your checkup, approve 1 validation email, and log direct evidence to unlock the remaining Venture Brain modules.';
}

const STARTING_POINTS = [
  { id: 'vague_idea',            icon: Lightbulb,  labelKey: 'onboarding.starting.vagueIdea.label', descKey: 'onboarding.starting.vagueIdea.desc' },
  { id: 'clear_idea',            icon: Target,     labelKey: 'onboarding.starting.clearIdea.label', descKey: 'onboarding.starting.clearIdea.desc' },
  { id: 'side_hustle',           icon: TrendingUp, labelKey: 'onboarding.starting.sideHustle.label', descKey: 'onboarding.starting.sideHustle.desc' },
  { id: 'no_idea',               icon: Brain,      labelKey: 'onboarding.starting.noIdea.label', descKey: 'onboarding.starting.noIdea.desc' },
  { id: 'impact',                icon: Users,      labelKey: 'onboarding.starting.impact.label', descKey: 'onboarding.starting.impact.desc' },
  { id: 'returning',             icon: Shield,     labelKey: 'onboarding.starting.returning.label', descKey: 'onboarding.starting.returning.desc' },
  // P5-3: additional starting points
  { id: 'team_venture',          icon: Users,      labelKey: 'onboarding.starting.team.label', descKey: 'onboarding.starting.team.desc' },
  { id: 'regulated_high_risk',   icon: Shield,     labelKey: 'onboarding.starting.regulated.label', descKey: 'onboarding.starting.regulated.desc' },
  { id: 'restart_after_failure', icon: Rocket,     labelKey: 'onboarding.starting.restart.label', descKey: 'onboarding.starting.restart.desc' },
];

const FOUNDATION_QUESTIONS = [
  {
    id: 'q_problem',
    questionKey: 'onboarding.question.problem.question', placeholderKey: 'onboarding.question.problem.placeholder', hintKey: 'onboarding.question.problem.hint',
  },
  {
    id: 'q_who',
    questionKey: 'onboarding.question.who.question', placeholderKey: 'onboarding.question.who.placeholder', hintKey: 'onboarding.question.who.hint',
  },
  {
    id: 'q_evidence',
    type: 'select',
    questionKey: 'onboarding.question.evidence.question', hintKey: 'onboarding.question.evidence.hint',
    options: [
      { value: 'none', labelKey: 'onboarding.question.evidence.option.none' },
      { value: 'personalExperience', labelKey: 'onboarding.question.evidence.option.personal' },
      { value: 'customerConversations', labelKey: 'onboarding.question.evidence.option.conversations' },
      { value: 'validated', labelKey: 'onboarding.question.evidence.option.validated' },
    ],
  },
  {
    id: 'q_runway',
    type: 'select',
    questionKey: 'onboarding.question.runway.question', hintKey: 'onboarding.question.runway.hint',
    options: [
      { value: 'none', labelKey: 'onboarding.question.runway.option.none' },
      { value: 'underThreeMonths', labelKey: 'onboarding.question.runway.option.underThree' },
      { value: 'threeToSixMonths', labelKey: 'onboarding.question.runway.option.threeToSix' },
      { value: 'sixPlusMonths', labelKey: 'onboarding.question.runway.option.sixPlus' },
    ],
  },
  {
    id: 'q_time',
    type: 'select',
    questionKey: 'onboarding.question.time.question', hintKey: 'onboarding.question.time.hint',
    options: [
      { value: 'none', labelKey: 'onboarding.question.time.option.none' },
      { value: 'underFiveHours', labelKey: 'onboarding.question.time.option.underFive' },
      { value: 'fiveToFifteenHours', labelKey: 'onboarding.question.time.option.fiveToFifteen' },
      { value: 'fifteenPlusHours', labelKey: 'onboarding.question.time.option.fifteenPlus' },
    ],
  },
  // P5-3: additional high-signal questions
  {
    id: 'q_fear',
    questionKey: 'onboarding.question.fear.question', placeholderKey: 'onboarding.question.fear.placeholder', hintKey: 'onboarding.question.fear.hint',
  },
  {
    id: 'q_regulatory',
    type: 'select',
    questionKey: 'onboarding.question.regulatory.question', hintKey: 'onboarding.question.regulatory.hint',
    options: [
      { value: 'no', labelKey: 'onboarding.question.regulatory.option.no' },
      { value: 'unsure', labelKey: 'onboarding.question.regulatory.option.unsure' },
      { value: 'yes', labelKey: 'onboarding.question.regulatory.option.yes' },
    ],
  },
];

// ─── Simple risk calculator ───────────────────────────────────────────────────

function calcSnapshot(startingPoint, answers, t) {
  const { hasRunway, hasTime, hasEvidence, hasProblem, hasWho, isRegulated } =
    evaluateFoundationAnswers(startingPoint, answers);

  let stage = t('onboarding.snapshot.stage.rough');
  if (startingPoint === 'side_hustle') stage = t('onboarding.snapshot.stage.traction');
  else if (startingPoint === 'clear_idea' && hasEvidence) stage = t('onboarding.snapshot.stage.validation');
  else if (startingPoint === 'no_idea') stage = t('onboarding.snapshot.stage.discovery');
  else if (startingPoint === 'regulated_high_risk') stage = t('onboarding.snapshot.stage.regulated');
  else if (startingPoint === 'team_venture') stage = t('onboarding.snapshot.stage.team');
  else if (startingPoint === 'restart_after_failure') stage = t('onboarding.snapshot.stage.restart');

  const risks = [];
  if (isRegulated)  risks.push(t('onboarding.snapshot.risk.regulated'));
  if (!hasRunway)   risks.push(t('onboarding.snapshot.risk.runway'));
  if (!hasTime)     risks.push(t('onboarding.snapshot.risk.time'));
  if (!hasEvidence) risks.push(t('onboarding.snapshot.risk.evidence'));
  if (!hasProblem)  risks.push(t('onboarding.snapshot.risk.problem'));
  if (!hasWho)      risks.push(t('onboarding.snapshot.risk.who'));

  const mainRisk = risks[0] || t('onboarding.snapshot.risk.default');

  let nextStep = t('onboarding.snapshot.next.default');
  if (isRegulated) nextStep = t('onboarding.snapshot.next.regulated');
  else if (startingPoint === 'side_hustle') nextStep = t('onboarding.snapshot.next.traction');
  else if (startingPoint === 'no_idea') nextStep = t('onboarding.snapshot.next.discovery');
  else if (!hasEvidence) nextStep = t('onboarding.snapshot.next.evidence');

  const cautions = [];
  if (isRegulated)  cautions.push(t('onboarding.snapshot.caution.regulated'));
  if (!hasRunway)   cautions.push(t('onboarding.snapshot.caution.runway'));
  if (!hasEvidence) cautions.push(t('onboarding.snapshot.caution.evidence'));
  cautions.push(t('onboarding.snapshot.caution.canonical'));

  return { stage, mainRisk, nextStep, cautions: cautions.slice(0, 3), risks, isRegulated };
}


// The historical local marker is a convenience only. The app's backend gate
// remains authoritative; it is set here only after the API confirms the intake.
export function markOnboardingDone() {
  try { localStorage.setItem(ONBOARDING_KEY, '1'); } catch (_) {}
}

export function isOnboardingDone() {
  try { return !!localStorage.getItem(ONBOARDING_KEY); } catch (_) { return true; }
}

export default function OnboardingPage() {
  const navigate = useNavigate();
  const { setStartingPoint } = useAssessment();
  const { logout } = useAuth();
  const { t, locale, setLocale } = useI18n();
  const nl = locale === 'nl';
  const [step, setStep] = useState(0);
  const [startingPoint, setLocalStartingPoint] = useState(null);
  const [entityTrack, setEntityTrack] = useState('COMMERCIAL');
  const [sectorFamily, setSectorFamily] = useState('other_hybrid_unknown');
  const [personaConstraints, setPersonaConstraints] = useState([]);
  const [firstValueClarity, setFirstValueClarity] = useState(null);
  const [answers, setAnswers] = useState({});
  const [presignupHydrated, setPresignupHydrated] = useState(false);
  const [questionIndex, setQuestionIndex] = useState(0);
  const [saveError, setSaveError] = useState(null);
  const [saving, setSaving] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const headingRef = useRef(null);
  const previousView = useRef(null);
  const savedRef = useRef(false);
  const wedgeStartedAtRef = useRef(Date.now());
  const question = FOUNDATION_QUESTIONS[questionIndex];
  const answer = answers[question.id] || '';
  const allAnswered = onboardingAnswersComplete(FOUNDATION_QUESTIONS, answers);
  const hasDraft = Boolean(startingPoint || Object.keys(answers).length);
  const snapshot = step === 3 ? calcSnapshot(startingPoint, answers, t) : null;
  const starting = STARTING_POINTS.find(item => item.id === startingPoint);
  const sectorPreview = resolveSectorRiskPreview(sectorFamily, Boolean(snapshot?.isRegulated || startingPoint === 'regulated_high_risk'));
  const personaRationale = step === 3
    ? buildPersonaPacingPreview({
      startingPoint,
      answers,
      entityTrack,
      constraints: personaConstraints,
      sectorPreview,
      nl,
    })
    : '';
  const stepLabels = nl
    ? ['Kennismaken', 'Vertrekpunt', 'Jouw situatie', 'Overzicht']
    : ['Welcome', 'Starting point', 'Your situation', 'Review'];

  useEffect(() => {
    try {
      const raw = sessionStorage.getItem(PRESIGNUP_SNAPSHOT_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed === 'object') {
        if (typeof parsed.starting_point === 'string' && parsed.starting_point) {
          setLocalStartingPoint(parsed.starting_point);
        }
        if (parsed.answers && typeof parsed.answers === 'object') {
          setAnswers(parsed.answers);
          setStep(2);
        } else if (parsed.starting_point) {
          setStep(1);
        }
        setPresignupHydrated(true);
      }
    } catch {
      // Ignore storage access errors in restricted environments.
    }
  }, []);

  useEffect(() => {
    const heading = headingRef.current;
    if (!heading) return;
    heading.focus({ preventScroll: true });
    if (previousView.current) {
      const bounds = heading.getBoundingClientRect();
      if (bounds.top < 40 || bounds.bottom > window.innerHeight) heading.scrollIntoView({ block: 'start', behavior: 'instant' });
    }
    previousView.current = { step, questionIndex };
  }, [step, questionIndex]);

  useEffect(() => {
    if (!hasDraft) return undefined;
    const warnBeforeLeaving = event => {
      if (savedRef.current) return;
      event.preventDefault();
      event.returnValue = '';
    };
    window.addEventListener('beforeunload', warnBeforeLeaving);
    return () => window.removeEventListener('beforeunload', warnBeforeLeaving);
  }, [hasDraft]);

  const visitStep = target => {
    if (saving || target < 0 || target > 3) return;
    if (target === 2 && !startingPoint) return;
    if (target === 3 && (!startingPoint || !allAnswered)) return;
    setSaveError(null);
    setStep(target);
  };
  const handleBack = () => {
    if (step === 2 && questionIndex > 0) setQuestionIndex(index => index - 1);
    else if (step === 3) { setQuestionIndex(FOUNDATION_QUESTIONS.length - 1); visitStep(2); }
    else visitStep(step - 1);
  };
  const handleNext = () => {
    if (saving) return;
    if (step === 0) visitStep(1);
    else if (step === 1 && startingPoint) visitStep(2);
    else if (step === 2 && answer.trim()) {
      if (questionIndex < FOUNDATION_QUESTIONS.length - 1) setQuestionIndex(index => index + 1);
      else visitStep(3);
    }
  };
  const editAnswer = index => {
    setQuestionIndex(index);
    visitStep(2);
  };

  async function handleSignOut() {
    if (saving || signingOut) return;
    if (hasDraft && !savedRef.current && !window.confirm(nl
      ? 'Je antwoorden zijn nog niet opgeslagen. Wil je uitloggen en dit concept verlaten?'
      : 'Your answers have not been saved. Sign out and leave this draft?')) return;
    setSigningOut(true);
    try {
      const result = await logout();
      if (result?.stale) return;
      navigate('/login', { replace: true });
    } finally {
      setSigningOut(false);
    }
  }

  async function handleFinish({ openActionCenterWedge = false } = {}) {
    if (saving || !starting || !allAnswered) return;
    setSaveError(null);
    setSaving(true);
    try {
      const requestSession = apiService.captureSession();
      const headers = apiService.getHeaders(requestSession);
      if (!headers.Authorization || !headers.Authorization.startsWith('Bearer ')) {
        setSaveError(t('onboarding.error.sessionExpired'));
        return;
      }
      const elapsedSeconds = Math.max(1, Math.round((Date.now() - wedgeStartedAtRef.current) / 1000));
      const payload = {
        starting_point: startingPoint,
        answers,
        entity_track: entityTrack,
        sector_family: sectorFamily,
        time_to_credible_route_seconds: elapsedSeconds,
      };
      if (personaConstraints.length > 0) {
        payload.persona_context = { constraints: personaConstraints };
      }
      if (firstValueClarity != null) {
        payload.first_value_clarity = firstValueClarity;
      }
      const response = await fetch(`${apiService.getApiBaseUrl()}/v1/onboarding/intake`, {
        method: 'POST',
        headers,
        credentials: 'include',
        body: JSON.stringify(payload),
      });
      const result = await apiService.handleResponse(response, requestSession);
      if (!result.success) {
        setSaveError(result.error || t('onboarding.error.save'));
        return;
      }
      // No local success or navigation until the owner-scoped server save succeeds.
      savedRef.current = true;
      markOnboardingDone();
      trackFunnelEvent('onboarding_completed', locale);
      try { sessionStorage.removeItem(PRESIGNUP_SNAPSHOT_KEY); } catch (_) {}
      setStartingPoint(startingPoint);
      if (openActionCenterWedge) {
        const draft = result.data?.recommended_outreach_draft || {
          action_type: 'SEND_VALIDATION_OUTREACH',
          subject: nl ? 'Korte vraag (15 min) over hoe jij dit nu aanpakt' : 'Quick 15-min question about how you handle this today',
          message_body: nl
            ? `Hoi [Naam],\n\nIk onderzoek hoe ${answers.q_who || 'doelgroep'} omgaat met ${answers.q_problem || 'dit vraagstuk'}. Ik verkoop niets — mag ik je 15 minuten spreken om te leren?\n\nGroet,\n[Jouw naam]`
            : `Hi [Name],\n\nI am learning how ${answers.q_who || 'teams'} deal with ${answers.q_problem || 'this workflow'}. Not selling anything — would you have 15 minutes for a quick chat?\n\nBest,\n[Your Name]`,
          rationale: personaRationale,
          entity_track: entityTrack,
          sector_family: sectorFamily,
        };
        try { sessionStorage.setItem(WEDGE_OUTREACH_DRAFT_KEY, JSON.stringify(draft)); } catch (_) {}
        navigate('/action-center?wedge=1', { replace: true, state: { wedgeDraft: draft } });
        return;
      }
      navigate(result.data?.first_action_path || onboardingFallbackPath(startingPoint), { replace: true });
    } catch (_error) {
      setSaveError(t('onboarding.error.network'));
    } finally {
      setSaving(false);
    }
  }

  const nextDisabled = saving || (step === 1 && !startingPoint) || (step === 2 && !answer.trim()) || (step === 3 && !allAnswered);
  return (
    <div className="cp-onboarding">
      <UnsavedDraftGuard when={() => hasDraft && !savedRef.current} busy={saving} />
      <header className="cp-onboarding-header">
        <a className="cp-onboarding-brand" href="/" aria-label="Changepreneurship"><span><ArrowUpRight size={23} aria-hidden="true" /></span><div><strong>Changepreneurship</strong><small>Venture-building simplified.</small></div></a>
        <div className="cp-onboarding-header-actions"><label className="cp-onboarding-language"><span className="sr-only">{nl ? 'Taal' : 'Language'}</span><select value={locale} onChange={event => setLocale(event.target.value)}><option value="nl">NL</option><option value="en">EN</option></select></label><button type="button" className="cp-onboarding-button cp-onboarding-secondary" disabled={saving || signingOut} onClick={handleSignOut}>{signingOut ? (nl ? 'Uitloggen…' : 'Signing out…') : (nl ? 'Uitloggen' : 'Sign out')}</button></div>
      </header>
      <div className="cp-onboarding-flow">
        <nav className="cp-onboarding-progress" aria-label={nl ? 'Kennismaking: vier stappen' : 'Introduction: four steps'}>
          <p>{nl ? 'Stap ' : 'Step '}{step + 1}{nl ? ' van 4' : ' of 4'}</p>
          <ol>{stepLabels.map((label, index) => <li key={label} data-state={index === step ? 'current' : index < step ? 'past' : 'future'}><button type="button" disabled={saving || (index > step && !(index === 2 && startingPoint) && !(index === 3 && allAnswered && startingPoint))} onClick={() => visitStep(index)} aria-current={index === step ? 'step' : undefined}><span className="cp-onboarding-step-number">{index < step ? <Check size={16} aria-hidden="true" /> : index + 1}</span><span>{label}</span></button></li>)}</ol>
        </nav>
        <main className={'cp-onboarding-content' + (step === 0 ? ' cp-onboarding-welcome' : '')}>
          {presignupHydrated && (
            <div className="mb-4 rounded-xl border border-cyan-500/30 bg-cyan-500/10 px-4 py-2.5 text-xs text-cyan-900 dark:text-cyan-100">
              {t('onboarding.presignupHydrated')}
            </div>
          )}
          {step === 0 && <>
            <h1 ref={headingRef} tabIndex={-1}>{t('onboarding.welcome.title')}</h1>
            <p className="cp-onboarding-lead">{t('onboarding.welcome.description')}</p>
            <div className="cp-onboarding-promise"><CheckCircle2 size={23} aria-hidden="true" /><div><h2>{t('onboarding.welcome.promiseTitle')}</h2><p>{t('onboarding.welcome.promise')}</p></div></div>
            <div className="cp-onboarding-caution"><AlertTriangle size={23} aria-hidden="true" /><div><h2>{t('onboarding.welcome.warningTitle')}</h2><p>{t('onboarding.welcome.warning')}</p></div></div>
            <p className="cp-onboarding-duration">{t('onboarding.welcome.duration')}</p>
          </>}
          {step === 1 && <>
            <h1 ref={headingRef} tabIndex={-1}>{t('onboarding.starting.title')}</h1>
            <p className="cp-onboarding-lead">{t('onboarding.starting.description')}</p>
            <fieldset className="cp-onboarding-starting-points"><legend className="sr-only">{t('onboarding.starting.title')}</legend>{STARTING_POINTS.map(item => {
              const Icon = item.icon;
              return <label key={item.id} className="cp-onboarding-starting-point" data-selected={startingPoint === item.id}><input type="radio" name="starting-point" value={item.id} checked={startingPoint === item.id} onChange={() => { setLocalStartingPoint(item.id); if (item.id === 'impact') { setEntityTrack('STICHTING'); setSectorFamily('social_impact_nonprofit_civic'); } }} /><Icon size={21} strokeWidth={1.8} aria-hidden="true" /><span><strong>{t(item.labelKey)}</strong><small>{t(item.descKey)}</small></span></label>;
            })}</fieldset>
            <div className="mt-6 space-y-4 rounded-xl border border-border bg-muted/40 p-4">
              <div>
                <h2 className="text-sm font-semibold text-foreground">{t('onboarding.entityTrack.label')}</h2>
                <p className="text-xs text-muted-foreground mb-2">{t('onboarding.entityTrack.hint')}</p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2" role="radiogroup" aria-label={t('onboarding.entityTrack.label')}>
                  <label className={`flex cursor-pointer items-start gap-2 rounded-lg border p-3 text-xs ${entityTrack === 'COMMERCIAL' ? 'border-primary bg-primary/10 text-foreground' : 'border-border bg-background text-muted-foreground'}`}>
                    <input type="radio" name="entity-track" value="COMMERCIAL" checked={entityTrack === 'COMMERCIAL'} onChange={() => setEntityTrack('COMMERCIAL')} className="mt-0.5 accent-primary" />
                    <span><strong className="block text-foreground">{t('onboarding.entityTrack.commercial.label')}</strong><span>{t('onboarding.entityTrack.commercial.desc')}</span></span>
                  </label>
                  <label className={`flex cursor-pointer items-start gap-2 rounded-lg border p-3 text-xs ${entityTrack === 'STICHTING' ? 'border-primary bg-primary/10 text-foreground' : 'border-border bg-background text-muted-foreground'}`}>
                    <input type="radio" name="entity-track" value="STICHTING" checked={entityTrack === 'STICHTING'} onChange={() => setEntityTrack('STICHTING')} className="mt-0.5 accent-primary" />
                    <span><strong className="block text-foreground">{t('onboarding.entityTrack.stichting.label')}</strong><span>{t('onboarding.entityTrack.stichting.desc')}</span></span>
                  </label>
                </div>
              </div>
              <div>
                <label htmlFor="onboarding-sector-select" className="block text-sm font-semibold text-foreground">{t('onboarding.sector.label')}</label>
                <p className="text-xs text-muted-foreground mb-2">{t('onboarding.sector.hint')}</p>
                <select id="onboarding-sector-select" className="cp-onboarding-input" value={sectorFamily} onChange={event => setSectorFamily(event.target.value)}>
                  {SECTOR_FAMILIES.map(sector => (
                    <option key={sector.id} value={sector.id}>{nl ? sector.labelNl : sector.labelEn}</option>
                  ))}
                </select>
                <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
                  <span className={`rounded-full border px-2.5 py-0.5 font-semibold ${sectorPreview.requiresProfessionalReview ? 'border-amber-500/40 bg-amber-500/10 text-amber-800' : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-700'}`}>
                    {t('onboarding.sector.tierBadge', { tier: sectorPreview.resolvedTier, risk: t(`onboarding.sector.risk.${sectorPreview.riskLevel}`) })}
                  </span>
                  {sectorPreview.requiresProfessionalReview && (
                    <span className="text-amber-800">{t('onboarding.sector.reviewRequired')}</span>
                  )}
                </div>
              </div>
              <div>
                <p className="text-sm font-semibold text-foreground">{t('onboarding.persona.label')}</p>
                <p className="text-xs text-muted-foreground mb-2">{t('onboarding.persona.hint')}</p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                  {PERSONA_CONSTRAINTS.map(constraint => {
                    const checked = personaConstraints.includes(constraint);
                    return (
                      <label key={constraint} className="flex cursor-pointer items-center gap-2 rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => setPersonaConstraints(prev => (
                            prev.includes(constraint) ? prev.filter(item => item !== constraint) : [...prev, constraint]
                          ))}
                          className="accent-primary"
                        />
                        <span>{t(`onboarding.persona.constraint.${constraint}`)}</span>
                      </label>
                    );
                  })}
                </div>
              </div>
            </div>
          </>}
          {step === 2 && <>
            <p className="cp-onboarding-question-number">{nl ? 'Vraag ' : 'Question '}{questionIndex + 1}{nl ? ' van ' : ' of '}{FOUNDATION_QUESTIONS.length}</p>
            <h1 ref={headingRef} tabIndex={-1} id="onboarding-question">{t(question.questionKey)}</h1>
            <p className="cp-onboarding-lead">{nl ? 'Begin met wat je vandaag weet. Je kunt je antwoord later aanpassen.' : 'Start with what you know today. You can edit your answer later.'}</p>
            {question.type === 'select' ? <select className="cp-onboarding-input" aria-labelledby="onboarding-question" value={answer} onChange={event => setAnswers(previous => ({ ...previous, [question.id]: event.target.value }))}><option value="">{t('onboarding.questions.chooseOption')}</option>{question.options.map(option => <option key={option.value} value={option.value}>{t(option.labelKey)}</option>)}</select> : <textarea className="cp-onboarding-input" aria-labelledby="onboarding-question" rows={4} value={answer} placeholder={t(question.placeholderKey)} onChange={event => setAnswers(previous => ({ ...previous, [question.id]: event.target.value }))} />}
            <details className="cp-onboarding-help" key={question.id}><summary><ChevronDown size={18} aria-hidden="true" />{nl ? 'Waarom vragen we dit?' : 'Why do we ask this?'}</summary><p>{t(question.hintKey)}</p>{questionIndex === 0 && <p>{t('onboarding.questions.intro')}</p>}</details>
          </>}
          {step === 3 && <>
            <h1 ref={headingRef} tabIndex={-1}>{nl ? 'Jouw vertrekpunt, in beeld.' : 'Your starting point, at a glance.'}</h1>
            <p className="cp-onboarding-lead">{nl ? 'Controleer je antwoorden voordat je verdergaat. Dit is een eerste indicatie op basis van wat je hebt ingevuld, geen gevalideerd oordeel.' : 'Check your answers before continuing. This is an initial indication based on what you entered, not a validated assessment.'}</p>
            {snapshot.isRegulated && <div className="cp-onboarding-caution"><Shield size={22} aria-hidden="true" /><div><h2>{t('onboarding.snapshot.regulatedTitle')}</h2><p>{t('onboarding.snapshot.regulated')}</p></div></div>}
            <div className="cp-onboarding-snapshot">
              <div><h2>{t('onboarding.snapshot.startingPoint')}</h2><p>{snapshot.stage}</p><small>{t(starting.labelKey)}</small><button type="button" className="cp-onboarding-edit" disabled={saving} onClick={() => visitStep(1)}>{nl ? 'Wijzigen' : 'Edit'}</button></div>
              <div><h2>{t('onboarding.snapshot.mainRisk')}</h2><p>{snapshot.mainRisk}</p>{snapshot.risks.length > 1 && <ul>{snapshot.risks.slice(1).map(risk => <li key={risk}>{risk}</li>)}</ul>}</div>
            </div>
            <div className="cp-onboarding-next-step"><Rocket size={24} aria-hidden="true" /><div><h2>{t('onboarding.snapshot.nextStep')}</h2><p>{snapshot.nextStep}</p></div></div>
            <section className="mt-4 rounded-xl border border-border bg-muted/40 p-4 space-y-2" data-testid="onboarding-triage-summary">
              <h2 className="text-sm font-semibold text-foreground">{t('onboarding.triage.title')}</h2>
              <div className="flex flex-wrap gap-2 text-xs">
                <span className="rounded-full border border-border bg-background px-2.5 py-0.5 font-medium text-foreground">
                  {t('onboarding.triage.trackLabel')}: {entityTrack === 'STICHTING' ? t('onboarding.entityTrack.stichting.label') : t('onboarding.entityTrack.commercial.label')}
                </span>
                <span className={`rounded-full border px-2.5 py-0.5 font-medium ${sectorPreview.requiresProfessionalReview ? 'border-amber-500/40 bg-amber-500/10 text-amber-800' : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-700'}`}>
                  {t('onboarding.triage.sectorLabel')}: {nl ? sectorPreview.labelNl : sectorPreview.labelEn} · {t('onboarding.sector.tierBadge', { tier: sectorPreview.resolvedTier, risk: t(`onboarding.sector.risk.${sectorPreview.riskLevel}`) })}
                </span>
              </div>
              <p className="text-xs text-muted-foreground leading-relaxed">
                <strong className="text-foreground">{t('onboarding.triage.pacingLabel')}: </strong>{personaRationale}
              </p>
              <div className="pt-2 border-t border-border/60">
                <p className="text-xs font-medium text-foreground">{t('onboarding.clarity.question')}</p>
                <p className="text-[11px] text-muted-foreground mb-1.5">{t('onboarding.clarity.hint')}</p>
                <div className="flex flex-wrap gap-1.5">
                  {[1, 2, 3, 4, 5].map(score => (
                    <button
                      key={score}
                      type="button"
                      onClick={() => setFirstValueClarity(score)}
                      className={`rounded-lg border px-2.5 py-1 text-xs transition-colors ${firstValueClarity === score ? 'border-primary bg-primary/15 font-semibold text-primary' : 'border-border bg-background text-muted-foreground hover:text-foreground'}`}
                    >
                      {t(`onboarding.clarity.${score}`)}
                    </button>
                  ))}
                </div>
              </div>
              <div className="pt-2 border-t border-border/60 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                <p className="text-xs text-muted-foreground">{t('onboarding.wedge.ctaNote')}</p>
                <button
                  type="button"
                  disabled={saving || !allAnswered}
                  onClick={() => handleFinish({ openActionCenterWedge: true })}
                  className="shrink-0 cp-onboarding-button cp-onboarding-secondary"
                  data-testid="onboarding-wedge-email-cta"
                >
                  {t('onboarding.wedge.ctaEmail')}
                  <ArrowRight size={16} aria-hidden="true" />
                </button>
              </div>
            </section>
            <div className="cp-onboarding-review"><h2>{nl ? 'Je antwoorden' : 'Your answers'}</h2><dl>{FOUNDATION_QUESTIONS.map((item, index) => <div key={item.id}><dt>{t(item.questionKey)}</dt><dd>{onboardingAnswerLabel(item, answers[item.id], t)}</dd><button type="button" className="cp-onboarding-edit" disabled={saving} onClick={() => editAnswer(index)} aria-label={(nl ? 'Wijzig: ' : 'Edit: ') + t(item.questionKey)}>{nl ? 'Wijzigen' : 'Edit'}</button></div>)}</dl></div>
            {snapshot.cautions.length > 0 && <div className="cp-onboarding-caution"><AlertTriangle size={22} aria-hidden="true" /><div><h2>{t('onboarding.snapshot.cautions')}</h2><ul>{snapshot.cautions.map(caution => <li key={caution}>{caution}</li>)}</ul></div></div>}
          </>}
          {saveError && <div role="alert" className="cp-onboarding-error"><AlertTriangle size={20} aria-hidden="true" /><p>{saveError}</p></div>}
          <footer className="cp-onboarding-footer">
            <div className="cp-onboarding-save-status"><Cloud size={23} aria-hidden="true" /><p role="status">{saving ? t('onboarding.saving') : (nl ? 'Je antwoorden worden na je controle opgeslagen.' : 'Your answers will be saved after your review.')}</p></div>
            <div className="cp-onboarding-actions">{step > 0 && <button type="button" className="cp-onboarding-button cp-onboarding-secondary" disabled={saving} onClick={handleBack}><ArrowLeft size={18} aria-hidden="true" />{t('common.previous')}</button>}<button type="button" className="cp-onboarding-button cp-onboarding-primary" disabled={nextDisabled} onClick={step === 3 ? () => handleFinish() : handleNext} aria-busy={saving}>{saving ? t('onboarding.saving') : step === 0 ? t('onboarding.welcome.start') : step === 1 ? t('onboarding.continue') : step === 2 ? (questionIndex === FOUNDATION_QUESTIONS.length - 1 ? (nl ? 'Bekijk mijn overzicht' : 'Review my answers') : t('assessment.shell.nextQuestion')) : (saveError ? (nl ? 'Opnieuw opslaan' : 'Retry saving') : (nl ? 'Opslaan en verder' : 'Save and continue'))}{saving ? <Loader2 size={18} className="animate-spin" aria-hidden="true" /> : <ArrowRight size={18} aria-hidden="true" />}</button></div>
          </footer>
        </main>
      </div>
    </div>
  );
}
