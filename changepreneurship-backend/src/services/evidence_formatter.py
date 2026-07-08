"""
EvidenceFormatter — S4-2
=========================
Converts raw source tokens and field paths into human-readable evidence sentences.

CEO requirement: Evidence must read as business reasoning, not backend debug output.
Example:
  Input:  source="PHASE_7_REPORT", field="what_broke", value="Onboarding takes 3x expected time"
  Output: "Business Prototype Test revealed delivery bottleneck: Onboarding takes 3x expected time"

MUST NOT expose raw field paths (e.g. "Phase 7 field what_broke was considered") to users.
"""

# ── Friendly source names ─────────────────────────────────────────────────────
_SOURCE_LABELS = {
    'PHASE_1_REPORT':        'Purpose Discovery Report',
    'PHASE_2_REPORT':        'Value Zone Analysis',
    'PHASE_3_REPORT':        'Market Validity Report',
    'PHASE_4_REPORT':        'Value Proposition Report',
    'PHASE_5_REPORT':        'Business Model Report',
    'PHASE_6_REPORT':        'Business Development Report',
    'PHASE_7_REPORT':        'Business Prototype Test',
    'EVIDENCE_LEDGER':       'Evidence Ledger',
    'USER_ACTION':           'Action History',
    'VOS_RECORD':            'Operating System Record',
    'POST_JOURNEY_DECISION': 'Post-Journey Decision',
    'VENTURE_STATE':         'Venture State',
    'FOUNDER_MATRIX':        'Founder Capacity Assessment',
    'DECISION_RECORD':       'Strategic Decision Log',
    'TASK_RECORD':           'Task Board',
    'DOCUMENT_RECORD':       'Document Library',
}

# ── Field-to-sentence templates ───────────────────────────────────────────────
# Format: (source_key, field_name) → template string with {value} placeholder
_FIELD_TEMPLATES = {
    ('PHASE_7_REPORT', 'what_broke'):
        'Business Prototype Test revealed delivery bottleneck: {value}',
    ('PHASE_7_REPORT', 'what_worked'):
        'Business Prototype Test confirmed working: {value}',
    ('PHASE_7_REPORT', 'customer_validation'):
        'Customer validation in prototype phase: {value}',
    ('PHASE_7_REPORT', 'delivery_performance'):
        'Delivery performance finding: {value}',
    ('PHASE_7_REPORT', 'revenue_generated'):
        'Revenue from prototype test: {value}',
    ('PHASE_7_REPORT', 'units_delivered'):
        'Prototype units delivered: {value}',
    ('PHASE_6_REPORT', 'operational_readiness'):
        'Operational readiness check: {value}',
    ('PHASE_6_REPORT', 'infrastructure_gaps'):
        'Infrastructure gap identified: {value}',
    ('PHASE_5_REPORT', 'revenue_model_viability'):
        'Revenue model assessment: {value}',
    ('PHASE_5_REPORT', 'cost_structure'):
        'Cost structure analysis: {value}',
    ('PHASE_4_REPORT', 'value_proposition_strength'):
        'Value proposition test result: {value}',
    ('PHASE_3_REPORT', 'market_size'):
        'Market size finding: {value}',
    ('PHASE_3_REPORT', 'competition_strength'):
        'Competitive analysis: {value}',
    ('PHASE_3_REPORT', 'target_customer'):
        'Target customer profile: {value}',
    ('PHASE_2_REPORT', 'value_zone_fit'):
        'Value zone fit: {value}',
    ('EVIDENCE_LEDGER', 'content'):
        'Direct evidence recorded: {value}',
    ('EVIDENCE_LEDGER', 'description'):
        '{value}',
    ('FOUNDER_MATRIX', 'time_available'):
        'Founder capacity — time available: {value}',
    ('FOUNDER_MATRIX', 'skills_gap'):
        'Founder skills gap identified: {value}',
}

# ── Fallback sentence builders ────────────────────────────────────────────────
_SOURCE_FALLBACK = {
    'PHASE_7_REPORT':        'Business Prototype Test finding: {value}',
    'PHASE_6_REPORT':        'Business Development check: {value}',
    'PHASE_5_REPORT':        'Business Model analysis: {value}',
    'PHASE_4_REPORT':        'Value Proposition test: {value}',
    'PHASE_3_REPORT':        'Market research finding: {value}',
    'PHASE_2_REPORT':        'Value zone finding: {value}',
    'PHASE_1_REPORT':        'Purpose discovery finding: {value}',
    'EVIDENCE_LEDGER':       'Evidence recorded: {value}',
    'FOUNDER_MATRIX':        'Founder assessment: {value}',
    'VOS_RECORD':            'Operating record: {value}',
    'POST_JOURNEY_DECISION': 'Post-journey decision: {value}',
}


class EvidenceFormatter:
    """
    Converts raw source tokens + field names + values into
    human-readable business evidence sentences.
    """

    @staticmethod
    def format_sentence(source: str, field: str | None, value: str | None) -> str | None:
        """
        Given a source key, optional field name, and optional value string,
        return a human-readable evidence sentence.

        Returns None if nothing meaningful can be produced.
        Does NOT expose raw source token or field path as the primary message.
        """
        if not value or not str(value).strip():
            return None

        value = str(value).strip()
        source_up = (source or '').upper()

        # Try exact (source, field) template
        if field:
            key = (source_up, field.lower())
            template = _FIELD_TEMPLATES.get(key)
            if template:
                return template.format(value=value)

        # Try source fallback
        fallback = _SOURCE_FALLBACK.get(source_up)
        if fallback:
            return fallback.format(value=value)

        # Generic fallback — readable source name + value
        source_label = _SOURCE_LABELS.get(source_up, source_up.replace('_', ' ').title())
        return f'{source_label}: {value}'

    @staticmethod
    def format_evidence_list(
        raw_items: list[dict],
        max_sentences: int = 6,
    ) -> list[str]:
        """
        Convert a list of raw evidence dicts to clean readable sentences.

        Each dict may have keys: source, field, value, description, content, title.
        Returns at most max_sentences strings. Deduplicates.
        """
        sentences = []
        seen = set()

        for item in raw_items:
            if len(sentences) >= max_sentences:
                break

            source = item.get('source', 'UNKNOWN')
            field  = item.get('field')
            value  = (
                item.get('description')
                or item.get('value')
                or item.get('content')
                or item.get('title')
            )

            sentence = EvidenceFormatter.format_sentence(source, field, value)
            if sentence and sentence not in seen:
                sentences.append(sentence)
                seen.add(sentence)

        return sentences

    @staticmethod
    def format_evidence_from_report(report_data: dict, source_key: str, max_sentences: int = 4) -> list[str]:
        """
        Extract human-readable evidence sentences from a phase report dict.
        Iterates over all fields and converts them.
        """
        if not report_data or not isinstance(report_data, dict):
            return []

        sentences = []
        seen = set()
        formatter = EvidenceFormatter()

        for field, value in report_data.items():
            if len(sentences) >= max_sentences:
                break
            if not value or field.startswith('_') or field in ('id', 'user_id', 'created_at', 'updated_at'):
                continue
            if isinstance(value, (dict, list)):
                continue

            sentence = formatter.format_sentence(source_key, field, str(value))
            if sentence and sentence not in seen:
                sentences.append(sentence)
                seen.add(sentence)

        return sentences

    @staticmethod
    def source_label(source_token: str) -> str:
        """Return user-friendly label for a source token."""
        return _SOURCE_LABELS.get(
            (source_token or '').upper(),
            (source_token or '').replace('_', ' ').title(),
        )
