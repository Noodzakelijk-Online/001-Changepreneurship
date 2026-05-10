"""
ValidationInterviewExecutor — Sprint 1 Execution Spine

Executor for SEND_VALIDATION_OUTREACH and VALIDATE_PHASE action types.

Takes VentureState + phase context → produces a structured validation
interview request message the founder can use to contact a target
customer/mentor.

Output is saved as action.result_data. External sending is NOT performed
(execution_is_mock=True is set). The status changes to EXECUTED once
the artifact is generated.

Executor contract:
  input:  UserAction (with phase_id, action_data, source_version)
  output: {
    artifact_type: "VALIDATION_INTERVIEW_REQUEST",
    phase_id: str,
    phase_name: str,
    subject: str,
    message_body: str,
    key_questions: [...],
    ideal_respondent: str,
    generated_at: ISO,
    execution_mode: "MOCK_EXECUTION" | "LIVE",
  }
"""
import logging
from datetime import datetime
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Phase-specific context for validation requests
# ---------------------------------------------------------------------------
_PHASE_CONTEXT = {
    'self_discovery': {
        'name': 'Self Discovery',
        'what_to_validate': 'founder archetype and motivations',
        'ideal_respondent': 'a trusted mentor or fellow entrepreneur who knows you',
        'key_questions': [
            'What do you see as my core strengths as a future entrepreneur?',
            'Which aspects of entrepreneurship do you think I am least prepared for?',
            'What type of venture do you think aligns best with my personality?',
        ],
    },
    'idea_discovery': {
        'name': 'Idea Discovery',
        'what_to_validate': 'the clarity and viability of the venture idea',
        'ideal_respondent': 'a potential customer or domain expert in your target market',
        'key_questions': [
            'When you hear about this idea, what problem do you think it solves?',
            'Have you experienced this problem yourself? How often?',
            'What solutions do you currently use? What do you wish were different?',
        ],
    },
    'market_research': {
        'name': 'Market Research',
        'what_to_validate': 'market pain, demand, and competitive landscape',
        'ideal_respondent': 'someone who currently experiences the pain point this venture addresses',
        'key_questions': [
            'On a scale of 1-10, how painful is this problem for you?',
            'How much would you pay to solve this completely?',
            'What have you already tried? What did not work?',
            'Who else do you know who has this problem?',
        ],
    },
    'business_pillars': {
        'name': 'Business Pillars',
        'what_to_validate': 'willingness to pay and business model assumptions',
        'ideal_respondent': 'a potential early customer or paying user',
        'key_questions': [
            'Would you pay for this? Under what conditions?',
            'What pricing model would feel fair to you?',
            'What would make you trust this company enough to be an early customer?',
        ],
    },
    'product_concept_testing': {
        'name': 'Product Concept Testing',
        'what_to_validate': 'product concept fit and feature priorities',
        'ideal_respondent': 'a target user in the demographic you are building for',
        'key_questions': [
            'Looking at this concept, what would you use it for?',
            'What is missing that would make you actually use this?',
            'What would you remove or simplify?',
            'Would you recommend this to someone else? Why or why not?',
        ],
    },
    'business_development': {
        'name': 'Business Development',
        'what_to_validate': 'go-to-market approach and partnership readiness',
        'ideal_respondent': 'a potential channel partner, reseller, or early investor',
        'key_questions': [
            'What would need to be true for you to partner with this venture?',
            'What channels do you think would be most effective to reach the target customer?',
            'What early traction signals would increase your confidence?',
        ],
    },
    'business_prototype_testing': {
        'name': 'Prototype Testing',
        'what_to_validate': 'prototype usability and MVP readiness',
        'ideal_respondent': 'a real potential user willing to test the prototype',
        'key_questions': [
            'Walk me through how you would use this. What is confusing?',
            'Would this solve the problem you described earlier?',
            'On a scale of 1-10, how likely are you to use this once it is available?',
            'What is the one thing we must fix before launch?',
        ],
    },
}

_DEFAULT_CONTEXT = {
    'name': 'Current Phase',
    'what_to_validate': 'your venture assumptions',
    'ideal_respondent': 'a potential customer or domain expert',
    'key_questions': [
        'What is your biggest concern about this idea?',
        'What would you need to see to believe this will work?',
        'Who else should I be talking to?',
    ],
}


class ValidationInterviewExecutor:
    """
    Generates a validation interview request artifact.

    Always sets execution_is_mock=True because this executor does NOT
    send any external messages — it only generates the draft artifact
    that the founder then uses manually.
    """

    EXECUTOR_TYPE = 'VALIDATION_INTERVIEW'

    def execute(
        self,
        action,  # UserAction instance
        venture_state: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Generate the validation interview artifact.

        Returns the result_data dict. Caller is responsible for persisting
        action.result_data and transitioning action status.
        """
        phase_id = action.phase_id or (action.action_data or {}).get('phase_id', '')
        ctx = _PHASE_CONTEXT.get(phase_id, _DEFAULT_CONTEXT)

        # Pull phase-specific details from venture state if available
        gate = {}
        if venture_state:
            gate = venture_state.get('phase_gates', {}).get(phase_id, {})

        phase_name = gate.get('name') or ctx['name']
        phase_status = gate.get('status', 'DRAFT_COMPLETE')

        # Build the message
        subject = f'Quick validation question about {phase_name}'

        body_lines = [
            f"Hi [Name],",
            f"",
            f"I am building a venture that is currently at the {phase_name} stage.",
            f"I need to validate: {ctx['what_to_validate']}.",
            f"",
            f"Would you be open to a 20-minute conversation?",
            f"",
            f"I would like to explore:",
        ]
        for i, q in enumerate(ctx['key_questions'], 1):
            body_lines.append(f"  {i}. {q}")

        body_lines += [
            f"",
            f"Your perspective would directly inform how I build this.",
            f"Happy to schedule a quick call at your convenience.",
            f"",
            f"Thank you for your time.",
        ]

        artifact = {
            'artifact_type': 'VALIDATION_INTERVIEW_REQUEST',
            'phase_id': phase_id,
            'phase_name': phase_name,
            'phase_status': phase_status,
            'subject': subject,
            'message_body': '\n'.join(body_lines),
            'key_questions': ctx['key_questions'],
            'ideal_respondent': ctx['ideal_respondent'],
            'instructions': (
                f'Copy this message and send it to {ctx["ideal_respondent"]}. '
                f'Record the outcome (SENT / REPLIED_POSITIVE / NO_RESPONSE) after you send it.'
            ),
            'generated_at': datetime.utcnow().isoformat(),
            'execution_mode': 'MOCK_EXECUTION',
            'content_preview': f'Validation request for {phase_name} — {ctx["what_to_validate"]}',
        }

        logger.info(
            '[ValidationInterviewExecutor] generated artifact for action_id=%s phase_id=%s',
            action.id, phase_id,
        )
        return artifact
