"""
MicroMentor Integration ΓÇö Sprint 4 (S4-02)
============================================
CEO (Section 12.1): External Integration ΓÇö Mentorship Outreach System.

"The system PROPOSES a message. The user APPROVES it. The system SENDS it.
 A copy of the content sent is logged and hashed."

Supported operations:
  SEARCH_MENTORS     ΓÇö AUTO_APPROVE (no external send)
  DRAFT_OUTREACH     ΓÇö AUTO_APPROVE (draft, not sent)
  SEND_OUTREACH      ΓÇö REQUIRES_APPROVAL (sends externally)
  DRAFT_FOLLOWUP     ΓÇö AUTO_APPROVE
  SEND_FOLLOWUP      ΓÇö REQUIRES_APPROVAL

Mentor search is enabled only when a real MicroMentor-compatible API endpoint
is configured. The service must not invent mentor profiles.
"""
import logging
import math
import os
from dataclasses import dataclass
from typing import Any, List, Optional

import requests

from src.utils.operator_safety_stop import (
    EXTERNAL_ACTIONS,
    require_capability_enabled,
)

logger = logging.getLogger(__name__)

# Platform identifier for audit logging
PLATFORM_MICROMENTOR = 'micromentor'
MAX_MENTOR_RESULTS = 20


class MicroMentorUnavailable(RuntimeError):
    """Safe, typed provider failure without response/body details."""

    def __init__(
        self,
        failure_type: str,
        *,
        retryable: bool = True,
        http_status: Optional[int] = None,
    ):
        super().__init__('MicroMentor integration is unavailable')
        self.failure_type = failure_type
        self.retryable = retryable
        self.http_status = http_status


@dataclass
class MentorProfile:
    id: str
    name: str
    expertise: List[str]
    location: str
    bio: str
    availability: str
    match_score: float  # 0.0-1.0


@dataclass
class OutreachDraft:
    subject: str
    body: str
    mentor_id: str
    platform: str
    estimated_read_time_seconds: int


class MicroMentorIntegration:
    """
    Thin integration boundary for MicroMentor-compatible endpoints.
    If no endpoint/token is configured, methods fail closed instead of
    returning generated profiles or assumed send receipts.
    """

    def search_mentors(
        self,
        expertise_tags: List[str],
        location: Optional[str] = None,
        max_results: int = 5,
    ) -> List[MentorProfile]:
        """
        Search for mentors matching expertise tags.
        AUTO_APPROVE ΓÇö read-only, no external send.
        Returns structured mentor list for UI display.
        """
        results = self._search_api(expertise_tags, location, max_results)
        logger.info(
            "MicroMentor search completed tag_count=%d location_supplied=%s "
            "result_count=%d",
            len(expertise_tags),
            bool(location),
            len(results),
        )
        return results

    def draft_outreach(
        self,
        mentor: MentorProfile,
        founder_context: dict,
    ) -> OutreachDraft:
        """
        Draft an outreach message using founder context.
        AUTO_APPROVE ΓÇö this is a draft only, not sent.
        founder_context: {venture_summary, specific_ask, founder_name}
        """
        draft = self._compose_outreach(mentor, founder_context)
        logger.info("MicroMentor outreach draft completed")
        return draft

    def send_outreach(
        self,
        draft: OutreachDraft,
        oauth_token: str,
    ) -> dict:
        """
        REQUIRES_APPROVAL ΓÇö sends the approved outreach message.
        Returns send receipt with message_id.
        Called only after UserActionService.mark_executed().
        """
        if not oauth_token:
            raise ValueError('OAuth token required to send outreach')
        result = self._send_api(draft, oauth_token)
        logger.info("MicroMentor outreach send completed")
        return result

    def get_connection_status(self, oauth_token: Optional[str]) -> dict:
        """Check if MicroMentor OAuth is connected."""
        return {
            'platform': PLATFORM_MICROMENTOR,
            'connected': bool(oauth_token),
            'scopes': ['read:mentors', 'send:messages'] if oauth_token else [],
        }

    def _search_api(
        self,
        expertise_tags: List[str],
        location: Optional[str],
        max_results: int,
    ) -> List[MentorProfile]:
        """Search real mentor endpoint and normalize the response."""
        api_url = os.environ.get('MICROMENTOR_API_URL')
        api_token = os.environ.get('MICROMENTOR_API_TOKEN')
        if not api_url or not api_token:
            raise MicroMentorUnavailable('not_configured', retryable=False)
        if (
            isinstance(max_results, bool)
            or not isinstance(max_results, int)
            or not 1 <= max_results <= MAX_MENTOR_RESULTS
        ):
            raise ValueError(
                f'max_results must be an integer from 1 to {MAX_MENTOR_RESULTS}'
            )

        payload = {
            'expertise': expertise_tags,
            'location': location,
            'max_results': max_results,
        }
        headers = {
            'Authorization': f'Bearer {api_token}',
            'Content-Type': 'application/json',
        }
        require_capability_enabled(EXTERNAL_ACTIONS)
        raw = self._post_json(
            api_url.rstrip('/') + '/mentors/search',
            payload=payload,
            headers=headers,
        )
        return self._mentor_profiles(raw, max_results=max_results)

    @staticmethod
    def _safe_text(
        value: Any,
        *,
        field_name: str,
        max_length: int,
        required: bool = False,
    ) -> str:
        if not isinstance(value, str):
            raise MicroMentorUnavailable('invalid_schema', retryable=False)
        value = value.strip()
        if (required and not value) or len(value) > max_length:
            raise MicroMentorUnavailable('invalid_schema', retryable=False)
        return value

    @classmethod
    def _mentor_profiles(
        cls,
        raw: Any,
        *,
        max_results: int,
    ) -> List[MentorProfile]:
        if isinstance(raw, dict):
            raw_list = raw.get('mentors')
        elif isinstance(raw, list):
            raw_list = raw
        else:
            raw_list = None
        if not isinstance(raw_list, list):
            raise MicroMentorUnavailable('invalid_schema', retryable=False)

        results = []
        for item in raw_list[:max_results]:
            if not isinstance(item, dict):
                raise MicroMentorUnavailable('invalid_schema', retryable=False)
            identifier = item.get('id')
            if isinstance(identifier, (str, int)) and not isinstance(
                identifier, bool
            ):
                identifier = str(identifier).strip()
            else:
                identifier = ''
            if not identifier or len(identifier) > 200:
                raise MicroMentorUnavailable('invalid_schema', retryable=False)

            expertise = item.get('expertise')
            if (
                not isinstance(expertise, list)
                or len(expertise) > 20
                or any(not isinstance(tag, str) for tag in expertise)
            ):
                raise MicroMentorUnavailable('invalid_schema', retryable=False)
            expertise = [tag.strip() for tag in expertise]
            if any(not tag or len(tag) > 100 for tag in expertise):
                raise MicroMentorUnavailable('invalid_schema', retryable=False)

            try:
                match_score = float(item.get('match_score'))
            except (TypeError, ValueError, OverflowError):
                raise MicroMentorUnavailable(
                    'invalid_schema', retryable=False
                ) from None
            if not math.isfinite(match_score) or not 0 <= match_score <= 1:
                raise MicroMentorUnavailable('invalid_schema', retryable=False)

            results.append(MentorProfile(
                id=identifier,
                name=cls._safe_text(
                    item.get('name'),
                    field_name='name',
                    max_length=200,
                    required=True,
                ),
                expertise=expertise,
                location=cls._safe_text(
                    item.get('location', ''),
                    field_name='location',
                    max_length=200,
                ),
                bio=cls._safe_text(
                    item.get('bio', ''),
                    field_name='bio',
                    max_length=5_000,
                ),
                availability=cls._safe_text(
                    item.get('availability', ''),
                    field_name='availability',
                    max_length=200,
                ),
                match_score=match_score,
            ))
        return results

    @staticmethod
    def _post_json(url: str, *, payload: dict, headers: dict) -> Any:
        try:
            response = requests.post(
                url,
                json=payload,
                headers=headers,
                timeout=15,
            )
            response.raise_for_status()
        except requests.Timeout:
            raise MicroMentorUnavailable('timeout') from None
        except requests.ConnectionError:
            raise MicroMentorUnavailable('connection') from None
        except requests.HTTPError as exc:
            status = getattr(getattr(exc, 'response', None), 'status_code', None)
            if not isinstance(status, int) or isinstance(status, bool):
                status = None
            retryable = status is None or status == 429 or status >= 500
            raise MicroMentorUnavailable(
                'http',
                retryable=retryable,
                http_status=status,
            ) from None
        except requests.RequestException:
            raise MicroMentorUnavailable('request') from None

        try:
            return response.json()
        except (TypeError, ValueError):
            raise MicroMentorUnavailable('invalid_json', retryable=False) from None

    def _compose_outreach(
        self,
        mentor: MentorProfile,
        founder_context: dict,
    ) -> OutreachDraft:
        """Create a draft message. Drafting does not send anything externally."""
        name = founder_context.get('founder_name', 'Founder')
        ask = founder_context.get('specific_ask', 'discuss my venture idea')
        venture = founder_context.get('venture_summary', 'an early-stage venture')
        expertise = ', '.join(mentor.expertise[:2]) if mentor.expertise else 'your area of expertise'

        subject = f"Seeking guidance on {expertise} ΓÇö {name}"
        body = (
            f"Hi {mentor.name},\n\n"
            f"My name is {name}, and I'm building {venture}. "
            f"I'm reaching out because your background in {expertise} aligns with a challenge I'm navigating.\n\n"
            f"Specifically, I'd love to {ask}.\n\n"
            f"Would you be open to a 20-minute conversation? I'm flexible on timing.\n\n"
            f"Best,\n{name}"
        )
        return OutreachDraft(
            subject=subject,
            body=body,
            mentor_id=mentor.id,
            platform=PLATFORM_MICROMENTOR,
            estimated_read_time_seconds=45,
        )

    def _send_api(self, draft: OutreachDraft, oauth_token: str) -> dict:
        """Send through the configured MicroMentor-compatible endpoint."""
        api_url = os.environ.get('MICROMENTOR_API_URL')
        if not api_url:
            raise MicroMentorUnavailable('not_configured', retryable=False)

        payload = {
            'mentor_id': draft.mentor_id,
            'subject': draft.subject,
            'body': draft.body,
        }
        headers = {
            'Authorization': f'Bearer {oauth_token}',
            'Content-Type': 'application/json',
        }
        require_capability_enabled(EXTERNAL_ACTIONS)
        raw = self._post_json(
            api_url.rstrip('/') + '/messages',
            payload=payload,
            headers=headers,
        )
        if not isinstance(raw, dict):
            raise MicroMentorUnavailable('invalid_schema', retryable=False)
        message_id = raw.get('message_id', raw.get('id'))
        status = raw.get('status')
        if (
            not isinstance(message_id, (str, int))
            or isinstance(message_id, bool)
            or not str(message_id).strip()
            or len(str(message_id)) > 200
            or not isinstance(status, str)
            or not status.strip()
            or len(status) > 100
        ):
            raise MicroMentorUnavailable('invalid_schema', retryable=False)
        return {
            'message_id': str(message_id).strip(),
            'status': status.strip(),
        }
