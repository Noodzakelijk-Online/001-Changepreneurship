"""Owner-confirmation gates for high-consequence founder decisions."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime

from src.models.assessment import db
from src.models.commitment_gate import CommitmentConfirmation


COMMITMENT_TYPES = (
    'QUIT_JOB',
    'INCORPORATE',
    'TAKE_LOAN',
    'SIGN_LEASE',
    'ACCEPT_INVESTMENT',
    'HIRE_DEVELOPER',
    'BUY_INVENTORY',
    'PAID_ADS',
    'PUBLIC_LAUNCH',
    'SEND_INVESTOR_MATERIALS',
)
COMMITMENT_DISCLOSURE_VERSION = 'commitment-confirmation-v1'

COMMITMENT_PREFLIGHT_CHECKS = {
    'QUIT_JOB': [
        'Confirm >= 6 months unencumbered liquid personal runway',
        'Verify continuous healthcare, disability, and household insurance coverage',
        'Confirm zero unhedged statutory benefit cliff and alignment with dependants',
    ],
    'INCORPORATE': [
        'Confirm zero benefit-cliff disqualification from entity registration',
        'Verify banking KYB / director eligibility and clear employer or university IP',
        'Lock co-founder reverse vesting (4yr/1yr cliff) and IP assignments if co-founding',
    ],
    'TAKE_LOAN': [
        'Verify stable repayment capacity without risking dependant survival floor',
        'Obtain spousal/household consent before any personal guarantee',
    ],
    'SIGN_LEASE': [
        'Validate recurring buyer demand before fixed multi-month facility commitments',
        'Ring-fence household survival reserve separately from lease deposits',
    ],
    'ACCEPT_INVESTMENT': [
        'Finalize co-founder equity split, vesting cliff, deadlock breaker, and IP chain of title',
        'Review investment terms with independent legal counsel per platform safeguards',
    ],
    'HIRE_DEVELOPER': [
        'Ensure clean-room repository and written contractor IP assignment',
        'Hold at least 1 DIRECT or BEHAVIORAL validation signal before build spend',
    ],
    'BUY_INVENTORY': [
        'Secure validated pre-orders or signed buyer LOIs prior to stock purchase',
        'Separate inventory capital from personal living runway',
    ],
    'PAID_ADS': [
        'Validate plain-language value offer organically before spending ad budget',
        'Enforce strict pre-set SpendingCap relative to liquid runway',
    ],
    'PUBLIC_LAUNCH': [
        'Confirm active visa/work authorization and any regulated-sector review',
        'Prepare customer support loop, defect triage, and 14-day solo continuity runbook',
    ],
    'SEND_INVESTOR_MATERIALS': [
        'Ensure deliverables are APPROVED, non-stale, and free of anti-gaming flags',
        'Verify overperformance claims against external behavioral evidence',
    ],
}


class CommitmentConfirmationRequired(ValueError):
    def __init__(self, commitment_type: str):
        self.commitment_type = commitment_type
        super().__init__('Explicit owner confirmation is required')


class CommitmentGateError(ValueError):
    """Invalid or stale commitment confirmation request."""


class CommitmentGateService:
    _PATTERNS = {
        'QUIT_JOB': (
            r'\bquit(?:ting)?\s+(?:(?:my|your|their|the)\s+)?job\b',
            r'\bresign(?:ing|ation)?\b',
            r'\bleave\s+(?:(?:my|your|their|the)\s+)?employment\b',
        ),
        'INCORPORATE': (
            r'\bincorporat(?:e|es|ed|ing|ion)\b',
            r'\bregister\s+(?:a|the)\s+(?:company|business|legal entity)\b',
            r'\bform\s+(?:a|the)\s+(?:company|legal entity)\b',
        ),
        'TAKE_LOAN': (
            r'\b(?:take|borrow|get|apply for)\s+(?:(?:out|a|an)\s+)*(?:business\s+)?loan\b',
            r'\bborrow\s+(?:money|capital)\b',
        ),
        'SIGN_LEASE': (
            r'\bsign\s+(?:a|the)\s+(?:commercial\s+)?lease\b',
            r'\blease\s+agreement\b',
        ),
        'ACCEPT_INVESTMENT': (
            r'\baccept\s+(?:an?\s+)?(?:investment|investor(?:\s+offer)?)\b',
            r'\btake\s+(?:on\s+)?investment\b',
        ),
        'HIRE_DEVELOPER': (
            r'\bhire\s+(?:(?:a|an|the)\s+)?(?:software|app|web|product|technical)?\s*developers?\b',
            r'\b(?:engage|contract)\s+(?:(?:a|an|the)\s+)?(?:software|app|web|product|technical)\s+(?:developer|engineer|agency|contractor)\b',
        ),
        'BUY_INVENTORY': (
            r'\b(?:buy|purchase|order|stock\s+up\s+on)\s+(?:(?:the|some|initial)\s+)?(?:inventory|stock|products|goods)\b',
            r'\bcommit\s+to\s+(?:an?\s+)?inventory\s+purchase\b',
        ),
        'PAID_ADS': (
            r'\b(?:paid\s+ads?|paid\s+advertising|ad\s+campaign\s+budget)\b',
            r'\b(?:run|launch|buy|pay\s+for|spend\s+on)\s+(?:a\s+)?(?:paid\s+)?(?:advertising|ads?|ad\s+campaign)\b',
        ),
        'PUBLIC_LAUNCH': (
            r'\b(?:publicly\s+launch|public\s+launch|launch\s+publicly|launch\s+to\s+the\s+public)\b',
        ),
        'SEND_INVESTOR_MATERIALS': (
            r'\b(?:send|share|submit|distribute)\s+(?:(?:the|my|our)\s+)?(?:investor|pitch|fundraising)\s+(?:deck|materials|pitch|proposal)\b',
            r'\binvestor\s+materials\s+externally\b',
        ),
    }

    @classmethod
    def commitment_type_for_action(cls, action) -> str | None:
        action_type = getattr(action, 'action_type', '')
        normalized_action_type = action_type.strip().upper() if isinstance(action_type, str) else ''
        if normalized_action_type in COMMITMENT_TYPES:
            return normalized_action_type

        data = getattr(action, 'action_data', None)
        if isinstance(data, dict):
            explicit_type = data.get('commitment_type')
            if isinstance(explicit_type, str) and explicit_type.strip().upper() in COMMITMENT_TYPES:
                return explicit_type.strip().upper()

        searchable = [
            action_type,
            getattr(action, 'title', None),
            getattr(action, 'rationale', None),
            *cls._string_values(data),
        ]
        text = ' '.join(value[:5000] for value in searchable if isinstance(value, str)).casefold()
        for commitment_type in COMMITMENT_TYPES:
            if any(re.search(pattern, text, re.IGNORECASE) for pattern in cls._PATTERNS[commitment_type]):
                return commitment_type
        return None

    @classmethod
    def _string_values(cls, value, depth=0):
        if depth > 5:
            return []
        if isinstance(value, str):
            return [value]
        if isinstance(value, dict):
            return [
                text
                for child in value.values()
                for text in cls._string_values(child, depth + 1)
            ]
        if isinstance(value, (list, tuple)):
            return [
                text
                for child in value[:100]
                for text in cls._string_values(child, depth + 1)
            ]
        return []

    @staticmethod
    def action_fingerprint(action) -> str:
        payload = {
            'action_type': getattr(action, 'action_type', None),
            'action_data': getattr(action, 'action_data', None) or {},
            'title': getattr(action, 'title', None) or '',
            'rationale': getattr(action, 'rationale', None) or '',
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
        return hashlib.sha256(encoded.encode('utf-8')).hexdigest()

    def confirmation_for_action(self, user_id: int, action):
        commitment_type = self.commitment_type_for_action(action)
        if not commitment_type:
            return None
        return CommitmentConfirmation.query.filter_by(
            user_id=user_id,
            action_id=action.id,
            commitment_type=commitment_type,
            action_fingerprint=self.action_fingerprint(action),
            disclosure_version=COMMITMENT_DISCLOSURE_VERSION,
        ).first()

    def require_confirmation(self, user_id: int, action):
        commitment_type = self.commitment_type_for_action(action)
        if commitment_type and not self.confirmation_for_action(user_id, action):
            raise CommitmentConfirmationRequired(commitment_type)

    def confirm(
        self,
        *,
        user_id: int,
        action,
        commitment_type: str,
        acknowledged: bool,
        disclosure_version: str,
    ) -> CommitmentConfirmation:
        detected_type = self.commitment_type_for_action(action)
        requested_type = commitment_type.strip().upper() if isinstance(commitment_type, str) else ''
        if not detected_type or requested_type != detected_type:
            raise CommitmentGateError('Commitment type does not match the current action')
        if acknowledged is not True:
            raise CommitmentGateError('Explicit confirmation is required')
        if disclosure_version != COMMITMENT_DISCLOSURE_VERSION:
            raise CommitmentGateError('The confirmation disclosure is out of date')
        if action.approval_status not in {'PROPOSED', 'REVIEWED', 'APPROVED'}:
            raise CommitmentGateError('This action can no longer be confirmed')

        fingerprint = self.action_fingerprint(action)
        existing = CommitmentConfirmation.query.filter_by(
            user_id=user_id,
            action_id=action.id,
            commitment_type=detected_type,
            action_fingerprint=fingerprint,
            disclosure_version=COMMITMENT_DISCLOSURE_VERSION,
        ).first()
        if existing:
            return existing

        confirmation = CommitmentConfirmation(
            user_id=user_id,
            action_id=action.id,
            commitment_type=detected_type,
            action_fingerprint=fingerprint,
            disclosure_version=COMMITMENT_DISCLOSURE_VERSION,
            confirmed_at=datetime.utcnow(),
        )
        action.audit_trail = [
            *(action.audit_trail or []),
            {
                'event': 'COMMITMENT_CONFIRMED',
                'at': confirmation.confirmed_at.isoformat(),
                'by': f'user:{user_id}',
                'data': {
                    'commitment_type': detected_type,
                    'action_fingerprint': fingerprint,
                    'disclosure_version': COMMITMENT_DISCLOSURE_VERSION,
                },
            },
        ]
        db.session.add(confirmation)
        db.session.commit()
        return confirmation

    def preflight_summary(self, user_id: int, commitment_type: str) -> dict:
        """Return non-mutating human-enablement preflight checklist & live blockers."""
        normalized = commitment_type.strip().upper() if isinstance(commitment_type, str) else ''
        if normalized not in COMMITMENT_TYPES:
            raise CommitmentGateError('Unsupported commitment type')

        from src.services.human_enablement_service import HumanEnablementService

        health = HumanEnablementService().evaluate_health(user_id)
        action_key = normalized.lower()
        matching_blockers = [
            b
            for b in health.get('dynamic_blockers', [])
            if action_key in (b.get('what_is_blocked') or [])
            or 'all_active_activities' in (b.get('what_is_blocked') or [])
            or 'all_platform_activities' in (b.get('what_is_blocked') or [])
        ]
        return {
            'commitment_type': normalized,
            'disclosure_version': COMMITMENT_DISCLOSURE_VERSION,
            'checklist': list(COMMITMENT_PREFLIGHT_CHECKS[normalized]),
            'enablement_status_label': health.get('overall_status_label', 'Unknown'),
            'spend_and_commitment_blocked': bool(health.get('spend_and_commitment_blocked')),
            'matching_blockers': matching_blockers,
        }
