"""
ProfessionalReviewService — S8-2
==================================
Fixed rule detection for regulated / high-risk venture domains.

Detects the domain and produces:
  - is_regulated (bool)
  - domain (str) — primary regulated domain, or None
  - domain_label (str) — human-readable label
  - block_reason (str) — why external-ready output is blocked
  - review_pack (list[dict]) — tasks user must complete before external-ready
  - compliance_notes (list[str]) — specific warnings per domain
  - cannot_claim (list[str]) — things AI/platform must not assert

CEO policy: AI must not give legal/tax conclusions.
Platform must not mark idea external-ready until professional review or redesign.
"""
from __future__ import annotations
import re
import logging
from typing import Any

from src.services.first_snapshot_service import (
    contains_regulated_phrase,
    normalized_text_contains_regulated_phrase,
    normalized_token_text,
)

logger = logging.getLogger(__name__)

# ── Regulated domain definitions ────────────────────────────────────────────

_DOMAIN_RULES: list[dict[str, Any]] = [
    {
        'domain': 'LEGAL',
        'label': 'Legal services',
        'keywords': ['legal', 'law', 'lawyer', 'lawyers', 'attorney', 'litigation', 'contract', 'intellectual property',
                     'employment law', 'paralegal', 'solicitor', 'barrister', 'court', 'arbitration'],
        'block_reason': (
            'Legal services require professional qualification and regulatory compliance. '
            'No platform output is a substitute for qualified legal advice.'
        ),
        'compliance_notes': [
            'Unauthorised practice of law is illegal in most jurisdictions.',
            'Client confidentiality and conflicts of interest require professional handling.',
            'Any legal document templates must carry professional review disclaimers.',
        ],
        'cannot_claim': [
            'This constitutes legal advice.',
            'This contract is legally binding.',
            'This complies with the law in your jurisdiction.',
        ],
        'review_pack': [
            {'task': 'Identify applicable legal regulatory body in your jurisdiction'},
            {'task': 'Consult a qualified solicitor/attorney before offering any legal output'},
            {'task': 'Define clearly what is information vs advice in your product'},
            {'task': 'Review professional liability and indemnity insurance requirements'},
        ],
    },
    {
        'domain': 'MEDICAL_HEALTH',
        'label': 'Medical / health',
        'keywords': ['medical', 'health', 'healthcare', 'clinical', 'diagnosis', 'treatment', 'therapy',
                     'pharma', 'pharmaceutical', 'pharmaceuticals', 'drug', 'drugs', 'medicine', 'hospital', 'patient', 'mental health',
                     'wellness', 'nursing', 'dentist', 'surgeon', 'prescription', 'fda', 'hipaa', 'ce marking'],
        'block_reason': (
            'Medical and health ventures face strict regulation (FDA, CE, HIPAA, CQC and equivalents). '
            'Clinical claims require evidence and regulatory approval.'
        ),
        'compliance_notes': [
            'Medical devices may require regulatory clearance (FDA 510k / CE mark) before sale.',
            'Health apps that make diagnostic claims may be regulated as medical devices.',
            'Patient data handling must comply with HIPAA (US) or GDPR (EU/UK).',
            'Do not make efficacy or diagnostic claims without clinical evidence.',
        ],
        'cannot_claim': [
            'This diagnoses any medical condition.',
            'This is a medical treatment or therapy.',
            'This replaces advice from a qualified medical professional.',
        ],
        'review_pack': [
            {'task': 'Determine if your product qualifies as a medical device under FDA/CE rules'},
            {'task': 'Consult a healthcare regulatory specialist before public launch'},
            {'task': 'Map data handling to HIPAA (if US) or GDPR Article 9 (health data)'},
            {'task': 'Define what claims your product may and may not make'},
            {'task': 'Review clinical evidence requirements for any efficacy claim'},
        ],
    },
    {
        'domain': 'DATA_PRIVACY_SURVEILLANCE',
        'label': 'Data privacy / surveillance',
        'keywords': ['surveillance', 'biometric', 'biometrics', 'gdpr', 'data broker'],
        'block_reason': (
            'Surveillance, biometric, and sensitive-data products require privacy, '
            'consent, security, and regulatory review before external use.'
        ),
        'compliance_notes': [
            'Biometric and surveillance processing may require a formal impact assessment.',
            'Consent or another lawful basis must be documented before collecting data.',
            'Data minimisation, retention, access, and deletion controls must be reviewed.',
        ],
        'cannot_claim': [
            'This processing is privacy-compliant without a jurisdiction-specific review.',
            'Biometric or surveillance data can be collected without explicit safeguards.',
        ],
        'review_pack': [
            {'task': 'Map data categories, lawful basis, recipients, and retention'},
            {'task': 'Complete a privacy and security impact assessment'},
            {'task': 'Obtain professional review before processing sensitive data'},
        ],
    },
    {
        'domain': 'FINANCE_REGULATED',
        'label': 'Finance / regulated financial services',
        'keywords': ['financial', 'finance', 'banking', 'bank', 'banks', 'investment', 'trading', 'broker', 'lending',
                     'credit', 'credit score', 'loan', 'mortgage', 'insurance', 'cryptocurrency', 'crypto',
                     'blockchain token', 'defi', 'wallet', 'payment', 'payments', 'money transmission', 'fx', 'forex',
                     'securities', 'sec filing', 'sec regulation', 'sec compliance',
                     'sec reporting', 'sec registration', 'sec enforcement',
                     'securities and exchange commission', 'fca', 'mifid', 'aml', 'kyc',
                     'regulated financial'],
        'block_reason': (
            'Financial services are highly regulated (FCA, SEC, MiFID II, etc). '
            'Offering regulated financial services without authorisation is illegal.'
        ),
        'compliance_notes': [
            'Providing investment advice requires authorisation in most jurisdictions.',
            'Payments / money transmission requires a licence (EMI, MSB, or equivalent).',
            'Crypto asset services face increasing regulation — check your jurisdiction.',
            'Consumer credit and lending require specific authorisation.',
        ],
        'cannot_claim': [
            'This is regulated financial advice.',
            'This investment is safe or guaranteed.',
            'This complies with AML/KYC requirements without professional setup.',
        ],
        'review_pack': [
            {'task': 'Identify the regulatory regime in your target market (FCA, SEC, MAS, ASIC, etc.)'},
            {'task': 'Determine if your service requires a licence or authorisation'},
            {'task': 'Consult a financial regulatory lawyer before accepting money'},
            {'task': 'Map your AML/KYC obligations and build a compliance framework'},
        ],
    },
    {
        'domain': 'EMPLOYMENT_IP_PATENT',
        'label': 'Employment / IP / patent',
        'keywords': ['employment', 'hr software', 'hiring', 'recruitment', 'payroll', 'patent', 'trademark',
                     'copyright', 'intellectual property', 'licensing', 'ip rights', 'non-compete', 'non-disclosure'],
        'block_reason': (
            'Employment platforms and IP-intensive ventures carry significant legal obligations. '
            'Employment law varies by jurisdiction and requires professional review.'
        ),
        'compliance_notes': [
            'Employment decisions assisted by software may trigger discrimination law.',
            'Patent applications require a qualified patent attorney.',
            'IP licensing terms must be reviewed by IP counsel.',
        ],
        'cannot_claim': [
            'This hiring decision is legally compliant.',
            'This IP is protected without formal registration.',
            'This contract cannot be challenged.',
        ],
        'review_pack': [
            {'task': 'Identify employment law obligations in your target market'},
            {'task': 'Consult an IP attorney before claiming or licensing IP'},
            {'task': 'Review any algorithmic decision-making for discrimination risk'},
        ],
    },
    {
        'domain': 'SAFETY_CRITICAL',
        'label': 'Safety-critical products',
        'keywords': ['safety critical', 'aerospace', 'aviation', 'automotive', 'self-driving', 'autonomous vehicle',
                     'nuclear', 'industrial safety', 'construction safety', 'fire safety', 'electrical safety',
                     'weapon', 'weapons', 'defense', 'military', 'explosive', 'pyrotechnic'],
        'block_reason': (
            'Safety-critical products carry liability and regulatory requirements '
            'that mandate professional engineering review and certification.'
        ),
        'compliance_notes': [
            'Safety-critical software requires formal verification and certification.',
            'Aerospace and automotive products require regulatory type approval.',
            'Defense-related products may require export licences.',
        ],
        'cannot_claim': [
            'This product is certified safe without independent verification.',
            'No professional safety review is needed for this product.',
        ],
        'review_pack': [
            {'task': 'Identify the safety standard applicable to your domain (ISO 26262, DO-178C, etc.)'},
            {'task': 'Engage a certified safety engineer early in product design'},
            {'task': 'Review liability and product insurance requirements'},
        ],
    },
    {
        'domain': 'CHILDREN_EDUCATION',
        'label': 'Children / education',
        'keywords': ['child', 'children', 'childcare', 'education children',
                     'school', 'schools', 'public school'],
        'block_reason': (
            'Products involving children or school settings require safeguarding, '
            'privacy, consent, and education-sector compliance review.'
        ),
        'compliance_notes': [
            'Child safeguarding and age-appropriate design obligations must be reviewed.',
            'Parental consent and children-data rules vary by jurisdiction.',
            'School procurement and student-record handling may add contractual duties.',
        ],
        'cannot_claim': [
            'This product is safe for children without an independent safeguarding review.',
            'Parental consent or children-data obligations do not apply.',
        ],
        'review_pack': [
            {'task': 'Map safeguarding and age-appropriate design requirements'},
            {'task': 'Review parental consent and children-data obligations'},
            {'task': 'Obtain professional review before use in a school setting'},
        ],
    },
    {
        'domain': 'PUBLIC_SECTOR',
        'label': 'Public sector / government procurement',
        'keywords': ['government', 'public sector', 'council', 'nhs', 'government contract', 'procurement',
                     'g-cloud', 'public service', 'public services', 'ministry', 'department', 'local authority', 'tender'],
        'block_reason': (
            'Public sector procurement follows strict rules (OJEU, G-Cloud, etc.) '
            'and requires specific compliance, accreditation, and security standards.'
        ),
        'compliance_notes': [
            'Public sector contracts may require Cyber Essentials or ISO 27001.',
            'GDPR and government data handling standards apply rigorously.',
            'Procurement processes have mandatory timelines and scoring criteria.',
        ],
        'cannot_claim': [
            'This product meets all government security standards without formal accreditation.',
        ],
        'review_pack': [
            {'task': 'Identify required security accreditations for your target framework'},
            {'task': 'Review procurement rules for your target country/framework'},
            {'task': 'Register on relevant procurement portals before bidding'},
            {'task': 'Get legal review of any proposed government contract terms'},
        ],
    },
]


class ProfessionalReviewService:
    """
    Fixed rule detection for regulated / high-risk domains.
    All logic is deterministic — AI does not decide domain classification.
    """

    def detect(self, text: str) -> dict[str, Any]:
        """
        Detect if the given text (idea description, problem statement, etc.)
        triggers professional review requirements.

        Returns:
            {
              is_regulated: bool,
              domain: str | None,        # e.g. 'LEGAL'
              domain_label: str | None,  # e.g. 'Legal services'
              block_reason: str | None,
              review_pack: list[dict],
              compliance_notes: list[str],
              cannot_claim: list[str],
            }
        """
        if not text or not isinstance(text, str):
            return self._not_regulated()

        normalized_text = normalized_token_text(text)
        for rule in _DOMAIN_RULES:
            if any(
                normalized_text_contains_regulated_phrase(
                    normalized_text,
                    keyword,
                )
                for keyword in rule['keywords']
            ):
                return {
                    'is_regulated': True,
                    'domain': rule['domain'],
                    'domain_label': rule['label'],
                    'block_reason': rule['block_reason'],
                    'review_pack': rule['review_pack'],
                    'compliance_notes': rule['compliance_notes'],
                    'cannot_claim': rule['cannot_claim'],
                }
        if contains_regulated_phrase(text):
            return {
                'is_regulated': True,
                'domain': 'REGULATED_OTHER',
                'domain_label': 'Regulated / high-risk domain',
                'block_reason': (
                    'This venture may operate in a regulated or high-risk domain. '
                    'External-ready output requires qualified professional review.'
                ),
                'review_pack': [
                    {'task': 'Identify the regulations that apply in each target jurisdiction'},
                    {'task': 'Obtain qualified professional review before external use'},
                ],
                'compliance_notes': [
                    'Requirements vary by product, customer, and jurisdiction.',
                ],
                'cannot_claim': [
                    'This venture is compliant without qualified professional review.',
                ],
            }
        return self._not_regulated()

    def detect_from_venture(self, venture_data: dict[str, Any]) -> dict[str, Any]:
        """
        Detect from a venture/onboarding data dict.
        Checks: idea description, problem statement, sector, venture name.
        """
        text_parts = []
        for key in ('idea_description', 'problem_statement', 'idea', 'sector',
                    'venture_name', 'product_description', 'target_market'):
            val = venture_data.get(key, '')
            if isinstance(val, str) and val:
                text_parts.append(val)
        combined = ' '.join(text_parts)
        return self.detect(combined)

    @staticmethod
    def _founder_blocker_text(blocker: Any) -> str:
        """Extract only canonical, privacy-safe text from a founder blocker."""
        if isinstance(blocker, str):
            return blocker.strip()
        if not isinstance(blocker, dict):
            return ''
        return ' '.join(
            value.strip()
            for key in ('reason', 'unlock_condition', 'message')
            if isinstance((value := blocker.get(key)), str) and value.strip()
        )

    def detect_for_user(self, user_id: int) -> dict[str, Any]:
        """Detect from the authenticated user's latest canonical venture data.

        Database errors deliberately propagate. Callers that gate export must
        fail closed rather than interpret unavailable data as an unregulated
        venture.
        """
        from src.models.founder_profile import FounderReadinessProfile
        from src.models.venture_record import VentureRecord

        text_parts = []
        profile = (
            FounderReadinessProfile.query
            .filter_by(user_id=user_id, is_latest=True)
            .first()
        )
        if profile:
            text_parts.extend(
                text
                for blocker in (profile.active_blockers or [])
                if (text := self._founder_blocker_text(blocker))
            )

        venture = (
            VentureRecord.query
            .filter_by(user_id=user_id, is_active=True)
            .order_by(VentureRecord.version.desc(), VentureRecord.id.desc())
            .first()
        )
        if venture:
            for field in (
                'idea_raw',
                'idea_clarified',
                'problem_statement',
                'target_user_hypothesis',
                'value_proposition',
                'venture_type',
                'founder_motivation_summary',
            ):
                value = getattr(venture, field, None)
                if isinstance(value, str) and value.strip():
                    text_parts.append(value.strip())

        return self.detect(' '.join(text_parts))

    @staticmethod
    def _not_regulated() -> dict[str, Any]:
        return {
            'is_regulated': False,
            'domain': None,
            'domain_label': None,
            'block_reason': None,
            'review_pack': [],
            'compliance_notes': [],
            'cannot_claim': [],
        }
