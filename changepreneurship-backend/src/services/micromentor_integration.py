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
import os
import logging
import requests
from dataclasses import dataclass
from typing import List, Optional

logger = logging.getLogger(__name__)

# Platform identifier for audit logging
PLATFORM_MICROMENTOR = 'micromentor'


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
            "MicroMentor search: %s tags, location=%s ΓåÆ %d results",
            expertise_tags, location, len(results),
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
        logger.info("MicroMentor outreach drafted for mentor=%s", mentor.id)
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
        logger.info(
            "MicroMentor outreach sent to mentor=%s result=%s",
            draft.mentor_id, result.get('status'),
        )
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
            raise RuntimeError('MicroMentor integration is not configured')

        payload = {
            'expertise': expertise_tags,
            'location': location,
            'max_results': max_results,
        }
        headers = {
            'Authorization': f'Bearer {api_token}',
            'Content-Type': 'application/json',
        }
        resp = requests.post(api_url.rstrip('/') + '/mentors/search', json=payload, headers=headers, timeout=15)
        resp.raise_for_status()

        raw = resp.json()
        raw_list = raw.get('mentors', raw if isinstance(raw, list) else [])
        results = []
        for i, item in enumerate(raw_list[:max_results]):
            results.append(MentorProfile(
                id=str(item.get('id') or f'mentor_{i}'),
                name=item.get('name') or 'Unnamed mentor',
                expertise=item.get('expertise', expertise_tags[:2]),
                location=item.get('location', location or 'Remote'),
                bio=item.get('bio', ''),
                availability=item.get('availability', 'Open to mentoring'),
                match_score=float(item.get('match_score', 0.75)),
            ))
        return results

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
            raise RuntimeError('MicroMentor integration is not configured')

        payload = {
            'mentor_id': draft.mentor_id,
            'subject': draft.subject,
            'body': draft.body,
        }
        headers = {
            'Authorization': f'Bearer {oauth_token}',
            'Content-Type': 'application/json',
        }
        resp = requests.post(api_url.rstrip('/') + '/messages', json=payload, headers=headers, timeout=15)
        resp.raise_for_status()
        return resp.json()
