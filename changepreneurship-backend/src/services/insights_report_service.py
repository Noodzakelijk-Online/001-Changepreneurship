"""
AI Insights Report Service
--------------------------
Generates the full Entrepreneur + Venture AI report by:
  1. Collecting all assessment responses for the user (all 7 phases)
  2. Building a rich structured prompt
  3. Calling Groq (llama-3.3-70b-versatile) in JSON mode — AI consensus
  4. Returning the full report dict
  5. Caching the result in Redis (TTL 3600s)
"""
import os
import json
import hashlib
import logging
import math
import time
from datetime import datetime
from typing import NamedTuple, Optional

from src.utils.operator_safety_stop import AI_PROVIDER, require_capability_enabled
from src.utils.production_config import (
  METERED_LLM_PROVIDER,
  configured_llm_provider,
  is_usable_provider_configuration_value,
  is_valid_llm_model,
)
from src.services.ai_guardrails import AIGuardrails
from src.services.ai_execution_errors import AIExecutionUncertain
from src.utils.redis_client import get_redis_client
from src.services.personal_cache_service import (
  PersonalCacheState,
  dashboard_summary_cache_key,
  fence_and_delete_personal_caches,
  personal_cache_erasure_fence_key,
  read_fenced_json_cache,
  write_fenced_json_cache,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# JSON schema description injected into the system prompt
# ---------------------------------------------------------------------------
REPORT_SCHEMA = """
Return ONLY a valid JSON object (no markdown fences) that strictly follows this schema:

{
  "entrepreneur": {
    "score": <int 0-100>,
    "archetype": <string, e.g. "Visionary Builder">,
    "tagline": <string, e.g. "The Passionate Disruptor">,
    "summary": <string, 2-3 sentences about the founder>,
    "radar": {
      "Motivation": <int>, "Personality": <int>, "Values": <int>,
      "Self-Awareness": <int>, "Life Support": <int>, "Resources": <int>,
      "Passion": <int>, "Skills": <int>, "Vision": <int>,
      "Leadership": <int>, "Team Building": <int>, "Culture": <int>
    },
    "dimensions": [
      {
        "name": <string>,
        "score": <int>,
        "description": <string, 1-2 sentences>,
        "subs": [ {"name": <string>, "score": <int>} ]
      }
    ],
    "phases": [
      {
        "id": <string, e.g. "self-discovery">,
        "title": <string, e.g. "Phase 1: Self-Discovery & Purpose">,
        "icon": <single emoji>,
        "score": <int>,
        "completed": <bool>,
        "cards": [
          {
            "name": <string>,
            "score": <int>,
            "description": <string, 1-2 sentences>,
            "subs": [ {"name": <string>, "score": <int>} ]
          }
        ]
      }
    ],
    "strengths": [ {"name": <string>, "score": <int>} ],
    "growth_areas": [ {"name": <string>, "score": <int>} ],
    "recent_activity": [
      {
        "type": <one of: "completed","progress","unlocked">,
        "icon": <one of: "✓","◐","★">,
        "color": <one of: "green","orange","purple">,
        "text": <string, short activity label, may use <b> tags for phase/strength name>
      }
    ]
  },
  "venture": {
    "score": <int 0-100>,
    "idea_name": <string>,
    "tagline": <string>,
    "summary": <string, 2-3 sentences about the venture>,
    "radar": {
      "Market Demand": <int>, "Problem-Solution Fit": <int>,
      "Business Model": <int>, "Strategic Thinking": <int>,
      "Positioning": <int>, "Customer Validation": <int>,
      "Competitive Analysis": <int>, "Market Sizing": <int>
    },
    "dimensions": [
      {
        "name": <string>,
        "score": <int>,
        "description": <string>,
        "subs": [ {"name": <string>, "score": <int>} ]
      }
    ],
    "phases": [
      {
        "id": <string>,
        "title": <string>,
        "icon": <emoji>,
        "score": <int or null if not started>,
        "completed": <bool>,
        "cards": [
          {
            "name": <string>,
            "score": <int>,
            "description": <string>,
            "subs": [ {"name": <string>, "score": <int>} ]
          }
        ]
      }
    ],
    "validation_pct": <int 0-100>,
    "runway_months": <int, estimated months of financial runway>,
    "months_to_profit": <int, estimated months until profitable>,
    "interviews_done": <int, number of customer interviews completed>,
    "interviews_target": 20,
    "competitors_validated": <int, number of competitors thoroughly analyzed>,
    "competitors_target": 5,
    "heatmap": {
      "Strategic":  [<int 0-100 for Business Model>,<int for Strategic Thinking>,<int for Market Demand>,<int for Customer Validation>,<int for Competitive Analysis>,<int for Market Sizing>],
      "Behavioral": [<int 0-100 for Business Model>,<int for Strategic Thinking>,<int for Market Demand>,<int for Customer Validation>,<int for Competitive Analysis>,<int for Market Sizing>],
      "Predictive": [<int 0-100 for Business Model>,<int for Strategic Thinking>,<int for Market Demand>,<int for Customer Validation>,<int for Competitive Analysis>,<int for Market Sizing>]
    }
  },
  "alignment": {
    "score": <int 0-100>,
    "combined_score": <int 0-100>,
    "sweet_spots": [
      {
        "ent_dim": <string, exact entrepreneur dimension name>,
        "ent_score": <int>,
        "ven_dim": <string, exact venture dimension name>,
        "ven_score": <int>,
        "relation": <one of: "Reinforces","Anchors","Differentiates","Informs","Enables">,
        "insight": <string, 2-3 sentences with specific stats/numbers. Use <b> for key phrases. Use <span class='highlight green'>text</span> for positive outcomes, <span class='highlight purple'>text</span> for strategic advantages>
      }
    ],
    "risk_zones": [
      {
        "ent_dim": <string>,
        "ent_score": <int>,
        "ven_dim": <string>,
        "ven_score": <string or int>,
        "relation": <one of: "Critical Gap","Compounding","Bottleneck","Limiting">,
        "insight": <string, 2-3 sentences naming the exact risk. Use <b> for key phrases. Use <span class='highlight red'>text</span> for danger signals>,
        "action": <string, specific actionable step, 5-10 words>
      }
    ],
    "untapped_potential": [
      {
        "strength_dim": <string>,
        "strength_score": <int>,
        "gap_dim": <string>,
        "gap_score": <string or int>,
        "relation": "Can Boost",
        "insight": <string, 2-3 sentences. Include <span class='highlight purple'>Estimated impact: +X to Y score</span> or unlock message>
      }
    ]
  },
  "readiness": {
    "entrepreneur_target": 75,
    "venture_target": 70,
    "alignment_target": 60,
    "unlocked": <bool>,
    "unlock_message": <string>
  }
}
"""

SYSTEM_PROMPT = """You are the Changepreneurship AI Analyst — an expert business psychologist and venture analyst.
Your job is to analyze a user's full entrepreneurship assessment and generate a comprehensive AI insights report.

The Changepreneurship platform assesses founders across 7 phases:
  Phase 1 — Self-Discovery & Purpose (entrepreneur psyche: motivation, values, self-awareness)
  Phase 2 — Passion, Skills & Vision (entrepreneur capabilities + early venture idea formation)
  Phase 3 — Strategy Development (venture business model and strategic thinking)
  Phase 4 — Market Intelligence (customer validation, competitors, market sizing)
  Phase 5 — Leadership & Culture (team building, culture, delegation)
  Phase 6 — AI & Future-Proofing (technology readiness, AI adoption)
  Phase 7 — Execution & Growth (planning, operations, scaling)

SCORING GUIDANCE:
  - Scores reflect quality of responses, depth of thinking, and readiness level
  - 85-100: Exceptional / investor-ready
  - 70-84: Strong / minor gaps
  - 55-69: Developing / needs focus
  - 40-54: Early stage / significant work needed
  - <40: Not yet addressed

ALIGNMENT GUIDANCE:
  - Sweet Spots: Find at LEAST 3 and up to 5. Where a founder STRENGTH directly reinforces a venture STRENGTH or compensates for a gap. Use verbs: Reinforces / Anchors / Differentiates / Informs / Enables.
  - Risk Zones: Find at LEAST 3 and up to 4. Where a founder WEAKNESS compounds a venture WEAKNESS (these are critical). Use labels: Critical Gap / Compounding / Bottleneck / Limiting. Each risk_zone MUST include a concrete 'action' field.
  - Untapped Potential: Find at LEAST 3. Where an unused founder strength could dramatically improve a venture gap. Always end insight with an estimated score impact using the purple highlight span.

INSIGHT TEXT RULES:
  - Be specific with numbers, percentages, and named dimensions
  - Insights must be 2-3 full sentences — substantive, not generic
  - Use HTML: <b>bold key phrases</b> for emphasis
  - Use <span class='highlight green'>positive callout</span> for wins
  - Use <span class='highlight red'>red warning text</span> for danger signals  
  - Use <span class='highlight purple'>purple text</span> for strategic insights and impact estimates
  - Example: "<b>Your 12-month runway is shorter than the 18 months needed.</b> This creates a <span class='highlight red'>6-month funding gap</span> that must be resolved before launch."

Be specific, honest, and actionable. Scores must be internally consistent.
Never contradict any deterministic Math Reality-Check numbers (LTV, LTV:CAC, runway, burn, contribution margin, TAM/SAM/SOM, or Stichting >=90% allocation) supplied in the prompt context.

CARD RULES:
  - Completed phases: generate 2-4 cards, each with 'subs' array (2-4 items). Sub scores within ±15 of card score.
  - Not-started phases: cards=[], score=null, completed=false.
  - Phase 1 entrepreneur cards: Motivation & Drive, Personality & Work Style, Values & Ethics, Self-Awareness, Life Support, Resources & Background.
  - Phase 2 entrepreneur cards: Passion Intensity, Skill Alignment, Vision Clarity. Venture cards: Market Demand Signals, Problem-Solution Fit.
  - Phase 3 venture cards: Business Model Design, Strategic Thinking, Competitive Positioning.
  - Phase 4 venture cards: Customer Validation, Competitive Analysis, Market Sizing & Trends.
  - Phase 5-7: generate 2-3 topically relevant cards per completed phase.
  - Card descriptions: 1-2 specific sentences, not generic filler.
""" + REPORT_SCHEMA


_ENTREPRENEUR_RADAR_KEYS = {
  "Motivation",
  "Personality",
  "Values",
  "Self-Awareness",
  "Life Support",
  "Resources",
  "Passion",
  "Skills",
  "Vision",
  "Leadership",
  "Team Building",
  "Culture",
}
_VENTURE_RADAR_KEYS = {
  "Market Demand",
  "Problem-Solution Fit",
  "Business Model",
  "Strategic Thinking",
  "Positioning",
  "Customer Validation",
  "Competitive Analysis",
  "Market Sizing",
}
_HEATMAP_KEYS = {"Strategic", "Behavioral", "Predictive"}
_SWEET_SPOT_RELATIONS = {
  "Reinforces",
  "Anchors",
  "Differentiates",
  "Informs",
  "Enables",
}
_RISK_RELATIONS = {
  "Critical Gap",
  "Compounding",
  "Bottleneck",
  "Limiting",
}


def _has_exact_keys(value, keys) -> bool:
  return isinstance(value, dict) and set(value) == set(keys)


def _is_text(value) -> bool:
  return isinstance(value, str) and bool(value.strip())


def _is_timezone_aware_iso_datetime(value) -> bool:
  if not _is_text(value):
    return False
  try:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
  except ValueError:
    return False
  return parsed.tzinfo is not None


def _is_icon(value) -> bool:
  return _is_text(value) and len(value) <= 8


def _is_int_in_range(value, minimum: int, maximum: Optional[int] = None) -> bool:
  if type(value) is not int or value < minimum:
    return False
  return maximum is None or value <= maximum


def _is_score(value) -> bool:
  return _is_int_in_range(value, 0, 100)


def _is_finite_number_in_range(value, minimum: float, maximum: float) -> bool:
  if isinstance(value, bool):
    return False
  if isinstance(value, int):
    return minimum <= value <= maximum
  if isinstance(value, float):
    return math.isfinite(value) and minimum <= value <= maximum
  return False


def _is_list_of(value, validator, *, minimum: int = 0, maximum: int | None = None) -> bool:
  return (
    isinstance(value, list)
    and len(value) >= minimum
    and (maximum is None or len(value) <= maximum)
    and all(validator(item) for item in value)
  )


def _is_score_item(value) -> bool:
  return (
    _has_exact_keys(value, {"name", "score"})
    and _is_text(value["name"])
    and _is_score(value["score"])
  )


def _is_scored_detail(value, *, card: bool = False) -> bool:
  if not _has_exact_keys(value, {"name", "score", "description", "subs"}):
    return False
  if not (
    _is_text(value["name"])
    and _is_score(value["score"])
    and _is_text(value["description"])
    and _is_list_of(
      value["subs"],
      _is_score_item,
      minimum=2 if card else 1,
      maximum=4 if card else None,
    )
  ):
    return False
  if card and any(
    abs(item["score"] - value["score"]) > 15
    for item in value["subs"]
  ):
    return False
  return True


def _is_phase(value) -> bool:
  if not _has_exact_keys(
    value,
    {"id", "title", "icon", "score", "completed", "cards"},
  ):
    return False
  if not (
    _is_text(value["id"])
    and _is_text(value["title"])
    and _is_icon(value["icon"])
    and type(value["completed"]) is bool
  ):
    return False
  if not value["completed"]:
    if value["score"] is not None:
      return False
  elif not _is_score(value["score"]):
    return False
  expected_card_minimum = 2 if value["completed"] else 0
  expected_card_maximum = 4 if value["completed"] else 0
  return _is_list_of(
    value["cards"],
    lambda card: _is_scored_detail(card, card=True),
    minimum=expected_card_minimum,
    maximum=expected_card_maximum,
  )


def _is_radar(value, required_keys) -> bool:
  return (
    _has_exact_keys(value, required_keys)
    and all(_is_score(score) for score in value.values())
  )


def _is_recent_activity(value) -> bool:
  return (
    _has_exact_keys(value, {"type", "icon", "color", "text"})
    and _is_text(value["type"])
    and value["type"] in {"completed", "progress", "unlocked"}
    and _is_text(value["icon"])
    and value["icon"] in {"✓", "◐", "★"}
    and _is_text(value["color"])
    and value["color"] in {"green", "orange", "purple"}
    and _is_text(value["text"])
  )


def _is_entrepreneur(value) -> bool:
  if not _has_exact_keys(
    value,
    {
      "score",
      "archetype",
      "tagline",
      "summary",
      "radar",
      "dimensions",
      "phases",
      "strengths",
      "growth_areas",
      "recent_activity",
    },
  ):
    return False
  return (
    _is_score(value["score"])
    and _is_text(value["archetype"])
    and _is_text(value["tagline"])
    and _is_text(value["summary"])
    and _is_radar(value["radar"], _ENTREPRENEUR_RADAR_KEYS)
    and _is_list_of(
      value["dimensions"],
      lambda item: _is_scored_detail(item, card=False),
      minimum=1,
    )
    and _is_list_of(
      value["phases"],
      _is_phase,
      minimum=1,
    )
    and _is_list_of(value["strengths"], _is_score_item)
    and _is_list_of(value["growth_areas"], _is_score_item)
    and _is_list_of(value["recent_activity"], _is_recent_activity)
  )


def _is_heatmap(value) -> bool:
  return (
    _has_exact_keys(value, _HEATMAP_KEYS)
    and all(
      isinstance(series, list)
      and len(series) == 6
      and all(_is_score(score) for score in series)
      for series in value.values()
    )
  )


def _is_venture(value) -> bool:
  if not _has_exact_keys(
    value,
    {
      "score",
      "idea_name",
      "tagline",
      "summary",
      "radar",
      "dimensions",
      "phases",
      "validation_pct",
      "runway_months",
      "months_to_profit",
      "interviews_done",
      "interviews_target",
      "competitors_validated",
      "competitors_target",
      "heatmap",
    },
  ):
    return False
  return (
    _is_score(value["score"])
    and _is_text(value["idea_name"])
    and _is_text(value["tagline"])
    and _is_text(value["summary"])
    and _is_radar(value["radar"], _VENTURE_RADAR_KEYS)
    and _is_list_of(
      value["dimensions"],
      lambda item: _is_scored_detail(item, card=False),
      minimum=1,
    )
    and _is_list_of(
      value["phases"],
      _is_phase,
      minimum=1,
    )
    and _is_score(value["validation_pct"])
    and _is_int_in_range(value["runway_months"], 0)
    and _is_int_in_range(value["months_to_profit"], 0)
    and _is_int_in_range(value["interviews_done"], 0)
    and type(value["interviews_target"]) is int
    and value["interviews_target"] == 20
    and _is_int_in_range(value["competitors_validated"], 0)
    and type(value["competitors_target"]) is int
    and value["competitors_target"] == 5
    and _is_heatmap(value["heatmap"])
  )


def _is_score_or_text(value) -> bool:
  return _is_score(value) or _is_text(value)


def _is_sweet_spot(value) -> bool:
  return (
    _has_exact_keys(
      value,
      {
        "ent_dim",
        "ent_score",
        "ven_dim",
        "ven_score",
        "relation",
        "insight",
      },
    )
    and _is_text(value["ent_dim"])
    and _is_score(value["ent_score"])
    and _is_text(value["ven_dim"])
    and _is_score(value["ven_score"])
    and _is_text(value["relation"])
    and value["relation"] in _SWEET_SPOT_RELATIONS
    and _is_text(value["insight"])
  )


def _is_risk_zone(value) -> bool:
  return (
    _has_exact_keys(
      value,
      {
        "ent_dim",
        "ent_score",
        "ven_dim",
        "ven_score",
        "relation",
        "insight",
        "action",
      },
    )
    and _is_text(value["ent_dim"])
    and _is_score(value["ent_score"])
    and _is_text(value["ven_dim"])
    and _is_score_or_text(value["ven_score"])
    and _is_text(value["relation"])
    and value["relation"] in _RISK_RELATIONS
    and _is_text(value["insight"])
    and _is_text(value["action"])
  )


def _is_untapped_potential(value) -> bool:
  return (
    _has_exact_keys(
      value,
      {
        "strength_dim",
        "strength_score",
        "gap_dim",
        "gap_score",
        "relation",
        "insight",
      },
    )
    and _is_text(value["strength_dim"])
    and _is_score(value["strength_score"])
    and _is_text(value["gap_dim"])
    and _is_score_or_text(value["gap_score"])
    and value["relation"] == "Can Boost"
    and _is_text(value["insight"])
  )


def _is_alignment(value) -> bool:
  return (
    _has_exact_keys(
      value,
      {
        "score",
        "combined_score",
        "sweet_spots",
        "risk_zones",
        "untapped_potential",
      },
    )
    and _is_score(value["score"])
    and _is_score(value["combined_score"])
    and _is_list_of(
      value["sweet_spots"],
      _is_sweet_spot,
      minimum=3,
      maximum=5,
    )
    and _is_list_of(
      value["risk_zones"],
      _is_risk_zone,
      minimum=3,
      maximum=4,
    )
    and _is_list_of(
      value["untapped_potential"],
      _is_untapped_potential,
      minimum=3,
    )
  )


def _is_readiness(value) -> bool:
  return (
    _has_exact_keys(
      value,
      {
        "entrepreneur_target",
        "venture_target",
        "alignment_target",
        "unlocked",
        "unlock_message",
      },
    )
    and type(value["entrepreneur_target"]) is int
    and value["entrepreneur_target"] == 75
    and type(value["venture_target"]) is int
    and value["venture_target"] == 70
    and type(value["alignment_target"]) is int
    and value["alignment_target"] == 60
    and type(value["unlocked"]) is bool
    and _is_text(value["unlock_message"])
  )


def _is_metering(value, *, expected_model: str) -> bool:
  return (
    _has_exact_keys(
      value,
      {"provider", "model", "input_tokens", "output_tokens"},
    )
    and value["provider"] == "groq"
    and value["model"] == expected_model
    and _is_int_in_range(value["input_tokens"], 1)
    and _is_int_in_range(value["output_tokens"], 1)
  )


def _is_consensus_metadata(value, *, expected_model: str) -> bool:
  if not _has_exact_keys(
    value,
    {"models", "confidence", "phases_analyzed", "responses_analyzed"},
  ):
    return False
  return (
    _is_list_of(
      value["models"],
      lambda model: (
        _has_exact_keys(model, {"model", "provider"})
        and model["model"] == expected_model
        and model["provider"] == "groq"
      ),
      minimum=1,
      maximum=1,
    )
    and _is_finite_number_in_range(value["confidence"], 0.0, 1.0)
    and _is_int_in_range(value["phases_analyzed"], 0)
    and _is_int_in_range(value["responses_analyzed"], 0)
  )


class InsightsContextMetadata(NamedTuple):
  """Immutable provenance captured from the exact context sent to the provider."""

  source_version: Optional[str]
  evidence_count: int
  blockers_remain: bool
  cannot_override: tuple[str, ...]


class InsightsContextUnavailableError(RuntimeError):
  """Canonical governance context could not be built safely."""


class InsightsPrompt(NamedTuple):
  """Immutable system and user content used for one metered provider request."""

  system: str
  user: str
  context: Optional[InsightsContextMetadata] = None

  @property
  def quote_text(self) -> str:
    """All provider-bound prompt content, exactly once, for token estimation."""
    return self.system + self.user

  def provider_messages(self) -> list[dict[str, str]]:
    return [
      {"role": "system", "content": self.system},
      {"role": "user", "content": self.user},
    ]


class _PrivateInsightsValue:
  """Immutable, redacted and deliberately unsupported by Flask's JSON default.

  repr=False on a dataclass is not enough: Flask recursively calls asdict.
  Do not add a dataclass decorator, __dict__, __iter__ or JSON/HTML adapter.
  """
  __slots__ = ()

  def __setattr__(self, _name, _value):
    raise AttributeError('Private insights values are immutable')

  def __delattr__(self, _name):
    raise AttributeError('Private insights values are immutable')

  def __repr__(self):
    return type(self).__name__ + '()'

  def __eq__(self, other):
    if type(other) is not type(self):
      return NotImplemented
    return all(getattr(self, name) == getattr(other, name) for name in self.__slots__)


class RegisteredInsightsContext(_PrivateInsightsValue):
  """Private server-built bindings, not authentication or a public payload.

  The future route must supply authenticated scalar IDs and its one absolute
  deadline. Frozen JSON preserves the exact request without mutable dict aliases.
  Never serialize this object: it contains founder input and database credentials.
  """
  __slots__ = ('user_id', 'reservation_id', 'attempt_key', 'request_identity',
    'request_json', 'database_url', 'deadline', 'outer_binding')

  def __init__(self, user_id, reservation_id, attempt_key, request_identity,
      request_json, database_url, deadline, outer_binding=None):
    values = (user_id, reservation_id, attempt_key, request_identity,
      request_json, database_url, deadline, outer_binding)
    for name, value in zip(self.__slots__, values, strict=True):
      object.__setattr__(self, name, value)


class RegisteredInsightsResult(_PrivateInsightsValue):
  """Known execution evidence survives rejected output; never API-serialize."""
  __slots__ = ('status', 'execution', 'report')

  def __init__(self, status, execution, report=None):
    object.__setattr__(self, 'status', status)
    object.__setattr__(self, 'execution', execution)
    object.__setattr__(self, 'report', report)

  @property
  def execution_claim(self):
    return self.execution.claim


class RegisteredCachePublication(_PrivateInsightsValue):
  """Private cache observation, not a financial receipt or response payload."""
  __slots__ = ('status',)

  def __init__(self, status):
    if status not in ('confirmed', 'denied', 'unconfirmed'):
      raise ValueError('Invalid registered publication observation')
    object.__setattr__(self, 'status', status)

  def __bool__(self):
    # In particular, bool(denied/unconfirmed) must not become success in the
    # legacy route's bool(cache_publisher(...)) compatibility path.
    raise TypeError('Inspect the explicit registered publication status')


class InsightsReportService:
  """Generate AI-powered full insights report for a user."""

  PROVIDER = METERED_LLM_PROVIDER
  DEFAULT_MODEL = "llama-3.3-70b-versatile"
  MAX_OUTPUT_TOKENS = 8192
  RESPONSE_FORMAT = {"type": "json_object"}
  TEMPERATURE = 0.3
  PROVIDER_TIMEOUT = 90
  CACHE_PROTOCOL = 4
  CACHE_TTL = 3600  # 1 hour
  GENERATION_LOCK_TTL = 180
  GENERATION_LOCK_WAIT = 180
  ENABLE_CACHE = True
  REQUIRED_REPORT_SECTIONS = (
    "entrepreneur",
    "venture",
    "alignment",
    "readiness",
  )

  def __init__(self):
    self.configured_provider = configured_llm_provider(os.environ)
    configured_model = os.getenv("LLM_MODEL")
    self.groq_model = (
      self.DEFAULT_MODEL
      if configured_model is None
      else configured_model
    )
    configured_key = os.getenv("GROQ_API_KEY")
    self.groq_key = (
      configured_key
      if (
        self.configured_provider == self.PROVIDER
        and is_valid_llm_model(self.groq_model)
        and is_usable_provider_configuration_value(configured_key)
      )
      else None
    )
    self._redis = None

  # ------------------------------------------------------------------
  # Public API
  # ------------------------------------------------------------------

  def will_hit_cache(
    self,
    user_id: int,
    assessment_data: dict,
    *,
    prompt: Optional[InsightsPrompt] = None,
  ) -> bool:
    """
    True if generate_report() would return a cached result without calling the LLM.
    Callers use this to decide whether a metered charge applies (CEO §8.1
    "no incurred cost means no passed-on cost" — a cache hit costs nothing).
    """
    final_prompt = prompt or self.build_prompt(user_id, assessment_data)
    return self.get_cached_report(user_id, final_prompt) is not None

  def get_cached_report(
    self,
    user_id: int,
    prompt: InsightsPrompt,
  ) -> Optional[dict]:
    if not self.ENABLE_CACHE:
      return None
    cached = self._get_cache(self._cache_key(user_id, prompt))
    if not self._is_usable_report(cached, cached=True, user_id=user_id):
      return None
    return dict(cached)

  def probe_cached_report(
    self,
    user_id: int,
    prompt: InsightsPrompt,
  ) -> tuple[bool, Optional[dict]]:
    """Read a cache entry while distinguishing a miss from Redis failure."""
    if not self.ENABLE_CACHE:
      return False, None
    available, cached = self._read_cache(
      self._cache_key(user_id, prompt),
    )
    if not available:
      return False, None
    if not self._is_usable_report(cached, cached=True, user_id=user_id):
      return True, None
    return True, dict(cached)

  def probe_personal_cache_state(self, user_id: int) -> PersonalCacheState:
    """Recheck the founder-data fence immediately before a success response.

    An unconfigured Redis deployment has no persistent cache boundary to
    consult. A configured but unavailable deployment fails closed, while the
    shared fenced read distinguishes an active erasure fence from an ordinary
    available boundary without exposing that distinction to the founder.
    """
    redis = self._get_redis()
    if redis is None and not os.getenv("REDIS_URL", ""):
      return PersonalCacheState.AVAILABLE
    state, _cached = read_fenced_json_cache(
      redis,
      user_id=user_id,
      cache_key=f"insights:privacy-boundary:{int(user_id)}",
    )
    return state

  @staticmethod
  def cache_revision(report: Optional[dict]) -> Optional[str]:
    if not isinstance(report, dict):
      return None
    generated_at = report.get("generated_at")
    return generated_at if isinstance(generated_at, str) else None

  def generation_lock(self, user_id: int, prompt: InsightsPrompt):
    """Return the cross-process single-flight lock for this exact request."""
    redis = self._get_redis()
    if not self.ENABLE_CACHE or not redis:
      return None
    lock_key = self._cache_key(user_id, prompt).replace(
      "insights:report:",
      "insights:generation:",
      1,
    )
    return redis.lock(
      lock_key,
      timeout=self.GENERATION_LOCK_TTL,
      blocking_timeout=self.GENERATION_LOCK_WAIT,
      thread_local=False,
    )

  def publish_cached_report(
    self,
    user_id: int,
    prompt: InsightsPrompt,
    report: dict,
  ) -> bool:
    """Publish only a fully settled provider result."""
    cached_report = {
      key: value
      for key, value in report.items()
      if key not in {
        "_metering",
        "_usage_unverifiable",
        "_from_cache",
      }
    }
    if not self._is_usable_report(
      cached_report,
      cached=True,
      user_id=user_id,
    ):
      return False
    return self._set_cache(
      self._cache_key(user_id, prompt),
      cached_report,
      user_id=user_id,
    )

  def publish_registered_cached_report(self, user_id, prompt, report, *,
      reservation_id, execution_claim):
    """Write/verify an exact settled result under its private execution claim.

    Not used by the HTTP route until its transaction/deadline handoff is ready.
    No legacy fallback, settlement, refund or marker resolution occurs here.
    """
    return self._registered_cached_report(user_id, prompt, report,
      reservation_id=reservation_id, execution_claim=execution_claim, write=True)

  def verify_registered_cached_report(self, user_id, prompt, report, *,
      reservation_id, execution_claim):
    """Visibility is confirmed only under the same live publication authority."""
    return self._registered_cached_report(user_id, prompt, report,
      reservation_id=reservation_id, execution_claim=execution_claim, write=False)

  def _registered_cached_report(self, user_id, prompt, report, *,
      reservation_id, execution_claim, write):
    from src.models.credits import AI_INSIGHTS_ATTEMPT_PREFIX
    from src.services import credit_service
    from src.services.insights_report_identity import snapshot_insights_report
    if not isinstance(prompt, InsightsPrompt):
      raise ValueError('A prepared insights prompt is required')
    try:
      payload, digest = snapshot_insights_report(report)
    except (TypeError, ValueError, UnicodeError):
      return RegisteredCachePublication('denied')
    key = self._cache_key(user_id, prompt)
    attempt = AI_INSIGHTS_ATTEMPT_PREFIX + hashlib.sha256(key.encode('utf-8')).hexdigest()
    status = 'denied'
    with credit_service.registered_publication_boundary(reservation_id, user_id,
        attempt, digest, execution_claim=execution_claim) as allowed:
      if allowed and self._is_usable_report(payload, cached=True, user_id=user_id):
        status = 'unconfirmed'
        if self.ENABLE_CACHE:
          if write:
            # A lost Redis reply is not proof of either non-publication or
            # authority. Always perform exact, fenced readback under this guard.
            self._set_cache(key, payload, user_id=user_id)
          available, observed = self._read_cache(key)
          if available and self._is_usable_report(observed, cached=True, user_id=user_id):
            # Python equality treats bool/int and int/float substitutions as
            # equal. Only the exact canonical, schema-valid settled payload
            # digest authorizes confirmation; internal cache flags are not data.
            _observed_payload, observed_digest = snapshot_insights_report(observed)
            if observed_digest == digest:
              status = 'confirmed'
    # Guard exit performs fresh SQL and confirms cleanup BEFORE returning this
    # observation. Backend loss may leave a Redis value and raises uncertainty.
    return RegisteredCachePublication(status)

  def generate_report(
    self,
    user_id: int,
    assessment_data: dict,
    prompt: Optional[InsightsPrompt] = None,
    *,
    allow_provider_dispatch: bool = False,
    bypass_cache: bool = False,
  ) -> dict:
    """
    Build or retrieve the full AI insights report.

    Args:
      user_id: DB user id
      assessment_data: dict with keys:
        'phases'     — list of {id, name, progress, completed}
        'responses'  — dict phase_id → list of response dicts
      prompt: exact prebuilt provider prompt when the caller already quoted it
      allow_provider_dispatch: fail closed on a cache miss when the route did
        not reserve credits and acquire the final consent/deletion boundary
      bypass_cache: dispatch even if the pre-lock probe found an older result;
        callers may set this only while holding the exact-request generation lock
    Returns:
      Full report dict (see REPORT_SCHEMA above).
    """
    final_prompt = prompt or self.build_prompt(user_id, assessment_data)
    if not bypass_cache:
      cached = self.get_cached_report(user_id, final_prompt)
      if cached is not None:
        logger.info(f"[InsightsReport] Cache HIT for user {user_id}")
        cached["_from_cache"] = True
        return cached
    if self.ENABLE_CACHE:
      logger.info(f"[InsightsReport] Cache MISS for user {user_id} — calling AI")
    else:
      logger.info(f"[InsightsReport] Cache disabled — generating fresh report for user {user_id}")

    if not allow_provider_dispatch:
      logger.info(
        "[InsightsReport] Provider dispatch not authorized for this request"
      )
      return self._fallback_report()

    report = self._call_groq(final_prompt)
    return self._finalize_report(report, user_id, assessment_data)

  def _finalize_report(self, report, user_id, assessment_data):
    """Common validation/provenance; never establishes execution authority."""

    # A provider outage is an unavailable result, not a synthetic report.
    if not self._is_usable_report(report, user_id=user_id):
      fallback = self._fallback_report()
      if (
        isinstance(report, dict)
        and report.get("_usage_unverifiable") is True
      ):
        fallback["_usage_unverifiable"] = True
      return fallback

    # Provider provenance only belongs to a usable provider result.
    report["generated_at"] = _now_iso()
    report["consensus"] = {
      "models": [{"model": self.groq_model, "provider": "groq"}],
      "confidence": self._calc_confidence(assessment_data),
      "phases_analyzed": len(assessment_data.get("phases", [])),
      "responses_analyzed": sum(
        len(v) for v in assessment_data.get("responses", {}).values()
      ),
    }

    return report

  def bind_registered_generation(self, user_id, reservation_id, prompt, *, deadline, outer_binding=None):
    """Bind server-owned scalars after explicit parent transaction handoff.

    Does not query, commit, rollback or remove the caller's session. The broker
    independently checks the actual committed reservation and current consent.
    The fixed internal approved HTTP route supplies its private outer binding.
    """
    from src.models.assessment import db
    from src.models.credits import AI_INSIGHTS_ATTEMPT_PREFIX
    if (any(type(value) is not int or value <= 0 for value in (user_id, reservation_id))
        or not isinstance(prompt, InsightsPrompt)
        or type(deadline) not in (int, float) or not math.isfinite(deadline)
        or not 3 < deadline - time.monotonic() <= 120):
      raise ValueError('Invalid registered insights binding')
    if db.session().in_transaction():
      raise ValueError('Explicit parent transaction handoff is required')
    if db.engine.url.drivername != 'postgresql+psycopg':
      raise ValueError('Registered insights require the supported PostgreSQL driver')
    if outer_binding is not None:
      from src.services.owner_http_operation_service import _binding
      _binding(outer_binding)
    request = self._provider_request(prompt)
    request_json = json.dumps(request, ensure_ascii=True, sort_keys=True,
      separators=(',', ':'), allow_nan=False)
    identity = self._cache_key(user_id, prompt, provider_request=request)
    attempt_key = AI_INSIGHTS_ATTEMPT_PREFIX + hashlib.sha256(identity.encode('utf-8')).hexdigest()
    return RegisteredInsightsContext(user_id, reservation_id, attempt_key, identity,
      request_json, db.engine.url.render_as_string(hide_password=False), deadline, outer_binding)

  def generate_registered_report(self, context, assessment_data, *, prompt, registry_channel=None):
    """One native registered generation with private typed control evidence.

    No cache read/write, charge, settlement, refund, transaction handoff or direct
    SDK fallback occurs here. A context is not a takeover/retry capability.
    Actual route integration and complete request-phase budgets remain gated.
    """
    from src.services import ai_execution_controller as controller
    from src.services.ai_execution_service import ExecutionClaim
    from src.services.ai_native_runtime import NativeOutcome
    if type(context) is not RegisteredInsightsContext:
      raise ValueError('A private registered insights context is required')
    expected = self.bind_registered_generation(context.user_id, context.reservation_id,
      prompt, deadline=context.deadline, outer_binding=context.outer_binding)
    if context != expected:
      raise ValueError('Registered insights bindings changed')
    if (self.configured_provider != self.PROVIDER
        or not is_valid_llm_model(self.groq_model)
        or not is_usable_provider_configuration_value(self.groq_key)):
      raise ValueError('Registered insights provider is unavailable')
    outcome = controller.run_registered_groq(context.database_url, context.user_id,
      context.reservation_id, context.attempt_key, json.loads(context.request_json),
      self.groq_key, deadline=context.deadline, **({'outer_binding': context.outer_binding}
        if context.outer_binding is not None else {}),
      **({'registry_channel': registry_channel} if registry_channel is not None else {}))
    # Inspect control evidence BEFORE interpreting any provider report content.
    if (type(outcome) is not controller.RegisteredOutcome
        or not isinstance(outcome.native, NativeOutcome)
        or not isinstance(outcome.claim, ExecutionClaim)
        or outcome.registry_confirmed is not True
        or outcome.registry_cleanup_confirmed is not True
        or outcome.native.local_exit_confirmed is not True
        or outcome.native.cleanup_confirmed is not True
        or not isinstance(outcome.durable_status, dict)
        or outcome.durable_status.get('local_state') != 'EXIT_CONFIRMED'
        or outcome.durable_status.get('provider_outcome') != outcome.native.provider_outcome):
      raise AIExecutionUncertain('Registered insights execution is unconfirmed')
    if (outcome.native.provider_outcome == 'NOT_DISPATCHED'
        and outcome.native.input_attempted is False):
      return RegisteredInsightsResult('not_dispatched', outcome)
    response = outcome.completed_provider_response
    if (outcome.native.provider_outcome != 'SUCCEEDED'
        or outcome.native.input_attempted is not True
        or not isinstance(response, dict)
        or set(response) != {'kind', 'content', 'input_tokens', 'output_tokens'}
        or response.get('kind') != 'response'
        or not isinstance(response.get('content'), str)
        or any(type(response.get(key)) is not int or not 0 <= response[key] <= 2**31 - 1
          for key in ('input_tokens', 'output_tokens'))):
      raise AIExecutionUncertain('Registered insights execution is unconfirmed')
    # Known success remains known even when ordinary postprocessing fails. Keep
    # its claim in the typed envelope, not in a provider-influenced dictionary.
    try:
      report = self._parse_provider_report(response['content'],
        response['input_tokens'], response['output_tokens'])
      if report.get('_usage_unverifiable') is True:
        return RegisteredInsightsResult('usage_unverifiable', outcome)
      report = self._finalize_report(report, context.user_id, assessment_data)
      if report.get('_fallback'):
        return RegisteredInsightsResult('unusable', outcome)
      return RegisteredInsightsResult('usable', outcome, report)
    except AIExecutionUncertain:
      raise
    except Exception as exc:
      logger.warning('[InsightsReport] registered output rejected error_type=%s', type(exc).__name__)
      return RegisteredInsightsResult('unusable', outcome)

  def build_prompt(self, user_id: int, assessment_data: dict) -> InsightsPrompt:
    """Build the complete immutable provider prompt, including canonical state."""
    user_prompt = self._build_user_prompt(assessment_data)
    venture_context_str = ''
    context_metadata = None
    try:
      from src.services.ai_context_builder import ai_context_builder
      venture_ctx = ai_context_builder.build_venture_context(user_id)
      # The builder timestamp changes on every read but is not evidence. Keep
      # the provider prompt deterministic for an unchanged canonical snapshot.
      venture_ctx.pop('generated_at', None)
      venture_context_str = ai_context_builder.format_context_for_prompt(venture_ctx)
      source_version = venture_ctx.get('source_version')
      context_metadata = InsightsContextMetadata(
        source_version=(
          str(source_version)
          if source_version is not None
          else None
        ),
        evidence_count=int(
          venture_ctx.get('evidence', {}).get('total', 0) or 0
        ),
        blockers_remain=bool(
          venture_ctx.get('venture_state', {}).get('blockers')
        ),
        cannot_override=tuple(
          str(rule)
          for rule in (
            venture_ctx.get('governance', {}).get('cannot_override') or ()
          )
        ),
      )
      logger.info(
        '[InsightsReport] S7-1 context injected: evidence=%d blockers=%s',
        context_metadata.evidence_count,
        context_metadata.blockers_remain,
      )
    except Exception as exc:
      logger.error(
        '[InsightsReport] canonical context construction failed '
        'error_type=%s',
        type(exc).__name__,
      )
      raise InsightsContextUnavailableError(
        'Canonical AI governance context is unavailable'
      ) from exc

    reality_check_str = self.build_reality_check_context(user_id)
    if reality_check_str:
      user_prompt = reality_check_str + '\n\n' + user_prompt

    if venture_context_str:
      user_prompt = venture_context_str + '\n\n' + user_prompt

    return InsightsPrompt(
      system=SYSTEM_PROMPT,
      user=user_prompt,
      context=context_metadata,
    )

  def get_deterministic_reality_checks(self, user_id: int) -> dict:
    """Evaluate deterministic MathRealityCheckService/RealityCheckEngine context (0 credits)."""
    try:
      from src.services.reality_check_engine import RealityCheckEngine
      return RealityCheckEngine().evaluate(user_id)
    except Exception as exc:
      logger.warning(
        '[InsightsReport] deterministic reality-check evaluation skipped error_type=%s',
        type(exc).__name__,
      )
      return {}

  @staticmethod
  def format_reality_check_context(reality_result: dict) -> str:
    """Format deterministic math reality checks into a prompt block without volatile timestamps."""
    if not isinstance(reality_result, dict) or not reality_result:
      return ''
    status = reality_result.get('status', 'insufficient_inputs')
    entity_track = reality_result.get('entity_track', 'COMMERCIAL')
    blocking_count = int(reality_result.get('blocking_count', 0) or 0)
    warning_count = int(reality_result.get('warning_count', 0) or 0)
    metrics = reality_result.get('metrics') or {}
    checks = reality_result.get('checks') or []
    contradictions = reality_result.get('contradictions') or []

    lines = [
      '=== DETERMINISTIC MATH REALITY-CHECK SUMMARY (authoritative — do not contradict) ===',
      f'Status: {status} | Track: {entity_track} | Blocking: {blocking_count} | Warnings: {warning_count}',
    ]
    if isinstance(metrics, dict) and metrics:
      metric_parts = [
        f'{key}={metrics[key]}'
        for key in sorted(metrics)
        if metrics[key] is not None
      ]
      if metric_parts:
        lines.append('Computed Decimal Metrics: ' + '; '.join(metric_parts))
    for chk in checks:
      if not isinstance(chk, dict):
        continue
      chk_status = chk.get('status')
      if chk_status in ('critical', 'warning', 'ok'):
        lines.append(
          f"Check [{str(chk_status).upper()}] {chk.get('id')}: {chk.get('explanation_en', '')}"
        )
        vs = chk.get('expected_vs_stated')
        if isinstance(vs, dict):
          lines.append(
            f"  Stated={vs.get('stated')} vs Computed={vs.get('computed')}"
          )
    for con in contradictions:
      if not isinstance(con, dict):
        continue
      lines.append(
        f"Contradiction [L{con.get('level')} {'BLOCKING' if con.get('blocking') else 'WARNING'}] "
        f"{con.get('type')}: {con.get('explanation', '')}"
      )
    lines.append(
      'Rule: Ground all financial, runway, unit-economics, and market-sizing statements in these deterministic values.'
    )
    lines.append('=== END DETERMINISTIC MATH REALITY-CHECK SUMMARY ===')
    return '\n'.join(lines)

  def build_reality_check_context(self, user_id: int) -> str:
    """Build deterministic reality-check prompt context for user_id without volatile fields."""
    reality_result = self.get_deterministic_reality_checks(user_id)
    return self.format_reality_check_context(reality_result)

  def invalidate_cache(self, user_id: int):
    """Fence and remove all founder-derived caches for an erased user.

    The persistent fence closes the race with an already-running generation:
    cache reads and publications use Lua scripts that atomically refuse work
    after the fence exists. This includes both metered insights and the local
    executive-summary dashboard. A configured-but-unreachable Redis deployment
    fails closed so account erasure cannot claim success while personal cache
    data may remain.
    """
    redis = self._get_redis()
    if not redis:
      # No configured Redis means there is no persistent cache to erase.
      return not bool(os.getenv("REDIS_URL", ""))
    return fence_and_delete_personal_caches(
      redis,
      user_id=user_id,
      exact_keys=(dashboard_summary_cache_key(user_id),),
      key_patterns=(f"insights:report:{user_id}:*",),
    )

  # ------------------------------------------------------------------
  # Prompt building
  # ------------------------------------------------------------------

  def _build_user_prompt(self, assessment_data: dict) -> str:
    phases = assessment_data.get("phases", [])
    responses = assessment_data.get("responses", {})

    lines = [
      "=== ASSESSMENT OVERVIEW ===",
      f"Total phases tracked: {len(phases)}",
      f"Completed phases: {sum(1 for p in phases if p.get('completed'))}",
      "",
    ]

    for phase in phases:
      pid = phase.get("id", "unknown")
      pname = phase.get("name", pid)
      progress = phase.get("progress", 0)
      completed = phase.get("completed", False)
      lines.append(
        f"Phase '{pid}' — {pname} | Progress: {progress:.0f}% | "
        f"{'Completed' if completed else 'In Progress'}"
      )
      phase_responses = responses.get(pid, [])
      if phase_responses:
        lines.append(f"  Responses ({len(phase_responses)} answers):")
        for resp in phase_responses[:8]:  # cap per phase to stay under token limit
          section = resp.get("section_id", "")
          q_text = resp.get("question_text", resp.get("question_id", ""))
          value = resp.get("response_value", "")
          if value is None:
            continue
          val_str = str(value)
          if len(val_str) > 80:
            val_str = val_str[:80] + "…"
          lines.append(f"    [{section}] Q: {q_text[:60]} → A: {val_str}")
      else:
        lines.append("  No responses yet for this phase.")
      lines.append("")

    lines.append(
      "Based on all the above, generate the complete AI insights report JSON."
    )
    return "\n".join(lines)

  # ------------------------------------------------------------------
  # Groq call
  # ------------------------------------------------------------------

  def _provider_request(self, prompt: InsightsPrompt) -> dict:
    """The exact non-secret request whose result may be reused."""
    return {
      "model": self.groq_model,
      "messages": prompt.provider_messages(),
      "response_format": dict(self.RESPONSE_FORMAT),
      "temperature": self.TEMPERATURE,
      "max_tokens": self.MAX_OUTPUT_TOKENS,
      "timeout": self.PROVIDER_TIMEOUT,
    }

  def _call_groq(self, prompt: InsightsPrompt) -> dict:
    if (
      self.configured_provider != self.PROVIDER
      or not is_valid_llm_model(self.groq_model)
      or not is_usable_provider_configuration_value(self.groq_key)
    ):
      logger.warning(
        "[InsightsReport] Provider configuration unavailable — using fallback"
      )
      return self._fallback_report()

    try:
      # Re-read deployment state at the final shared provider boundary.
      require_capability_enabled(AI_PROVIDER)
      # HTTP app/prompt preparation does not need an SDK client. Registered
      # generation imports it separately in the guarded network-only child.
      from groq import Groq
      # Import work can race an operator stop; keep the dispatch-side check
      # after that work as well. This is not atomic remote cancellation.
      require_capability_enabled(AI_PROVIDER)
      t0 = time.time()
      # One approved quote reserves one generation, not hidden SDK retries.
      # Close the per-request transport on success and every failure path.
      with Groq(api_key=self.groq_key, max_retries=0) as client:
        completion = client.chat.completions.create(
          **self._provider_request(prompt)
        )
      elapsed = time.time() - t0
      raw = completion.choices[0].message.content
      logger.info('[InsightsReport] Groq request completed in %.2fs', elapsed)
      usage = getattr(completion, 'usage', None)
      return self._parse_provider_report(raw, getattr(usage, 'prompt_tokens', None),
        getattr(usage, 'completion_tokens', None))

    except AIExecutionUncertain:
      # Execution uncertainty is a financial/privacy fence, not an ordinary
      # unavailable report. Never translate it into the route's refundable
      # fallback dictionary, even if no registry mutation ACK was received.
      raise
    except json.JSONDecodeError:
      logger.error("[InsightsReport] Groq returned invalid JSON")
      return self._fallback_report()
    except Exception as exc:
      logger.error(
        "[InsightsReport] Groq request failed error_type=%s",
        type(exc).__name__,
      )
      return self._fallback_report()

  def _parse_provider_report(self, raw, input_tokens, output_tokens):
    """Validate content and SDK usage without interpreting execution claims."""
    if not isinstance(raw, str) or not raw.strip():
      logger.error("[InsightsReport] Groq returned an empty response")
      return self._fallback_report()
    report = json.loads(raw)
    if not isinstance(report, dict):
      logger.error("[InsightsReport] Groq returned a non-object report")
      return self._fallback_report()
    for internal_key in (
      "_fallback", "_metering", "_usage_unverifiable", "_from_cache",
      "generated_at", "consensus",
    ):
      report.pop(internal_key, None)
    if not self._is_usable_report(report):
      logger.error("[InsightsReport] Groq returned an invalid report schema")
      return self._fallback_report()
    output_text = json.dumps(
      report,
      ensure_ascii=False,
      separators=(",", ":"),
      allow_nan=False,
    )
    output_allowed, guardrail_flags = AIGuardrails().check_output(
      output_text,
      task_type="insights_report",
    )
    if not output_allowed:
      logger.warning(
        "[InsightsReport] Provider output blocked by guardrails flags=%s",
        guardrail_flags,
      )
      return self._fallback_report()
    usage_is_valid = (
      isinstance(input_tokens, int)
      and not isinstance(input_tokens, bool)
      and input_tokens > 0
      and isinstance(output_tokens, int)
      and not isinstance(output_tokens, bool)
      and output_tokens > 0
    )
    if not usage_is_valid:
      logger.error("[InsightsReport] Groq returned unverifiable token usage")
      fallback = self._fallback_report()
      fallback["_usage_unverifiable"] = True
      return fallback
    # Keep provider metering alongside the internal report only. The route
    # consumes it into a receipt and removes it before returning the report.
    report["_metering"] = {
      "provider": "groq",
      "model": self.groq_model,
      "input_tokens": input_tokens,
      "output_tokens": output_tokens,
    }
    return report

  # ------------------------------------------------------------------
  # Cache helpers
  # ------------------------------------------------------------------

  def _get_redis(self):
    if self._redis is not None:
      return self._redis
    self._redis = get_redis_client()
    return self._redis

  def _cache_key(self, user_id: int, prompt: InsightsPrompt, *, provider_request=None) -> str:
    if prompt.context is None:
      context_identity = {"status": "unavailable"}
    else:
      context_identity = {
        "status": "available",
        "source_version": prompt.context.source_version,
        "evidence_count": prompt.context.evidence_count,
        "blockers_remain": prompt.context.blockers_remain,
        "cannot_override": list(prompt.context.cannot_override),
      }
    state = json.dumps(
      {
        "v": self.CACHE_PROTOCOL,
        "provider": self.PROVIDER,
        "request": self._provider_request(prompt) if provider_request is None else provider_request,
        "context": context_identity,
      },
      ensure_ascii=False,
      separators=(",", ":"),
      sort_keys=True,
      allow_nan=False,
    )
    fingerprint = hashlib.sha256(state.encode("utf-8")).hexdigest()
    return (
      f"insights:report:{user_id}:v{self.CACHE_PROTOCOL}:"
      f"{fingerprint}"
    )

  @staticmethod
  def _erasure_fence_key(user_id: int) -> str:
    return personal_cache_erasure_fence_key(user_id)

  def _read_cache(self, key: str) -> tuple[bool, Optional[dict]]:
    redis = self._get_redis()
    try:
      user_id = key.split(":", 3)[2]
      state, cached = read_fenced_json_cache(
        redis,
        user_id=int(user_id),
        cache_key=key,
      )
      return state is PersonalCacheState.AVAILABLE, cached
    except (IndexError, TypeError, ValueError) as exc:
      logger.warning(
        "[InsightsReport] invalid cache key error_type=%s",
        type(exc).__name__,
      )
      return False, None

  def _get_cache(self, key: str) -> Optional[dict]:
    return self._read_cache(key)[1]

  def _set_cache(self, key: str, data: dict, *, user_id: int) -> bool:
    state = write_fenced_json_cache(
      self._get_redis(),
      user_id=user_id,
      cache_key=key,
      data=data,
      ttl_seconds=self.CACHE_TTL,
    )
    return state is PersonalCacheState.AVAILABLE

  # ------------------------------------------------------------------
  # Helpers
  # ------------------------------------------------------------------

  @staticmethod
  def _calc_confidence(assessment_data: dict) -> float:
    phases = assessment_data.get("phases", [])
    if not phases:
      return 0.0
    completed = sum(1 for p in phases if p.get("completed"))
    return round(min(1.0, completed / max(1, len(phases))), 2)

  def _is_usable_report(
    self,
    report,
    *,
    cached: bool = False,
    user_id: Optional[int] = None,
  ) -> bool:
    if not isinstance(report, dict) or report.get("_fallback"):
      return False

    section_keys = set(InsightsReportService.REQUIRED_REPORT_SECTIONS)
    if cached:
      if set(report) != section_keys | {"generated_at", "consensus"}:
        return False
      if not (
        _is_timezone_aware_iso_datetime(report["generated_at"])
        and _is_consensus_metadata(
          report["consensus"],
          expected_model=self.groq_model,
        )
      ):
        return False
      try:
        cached_output = json.dumps(
          report,
          ensure_ascii=False,
          separators=(",", ":"),
          allow_nan=False,
        )
      except (TypeError, ValueError, OverflowError):
        return False
      output_allowed, _guardrail_flags = AIGuardrails().check_output(
        cached_output,
        task_type="insights_report_cache",
      )
      if not output_allowed:
        return False
    else:
      allowed_keys = section_keys | {"_metering"}
      if (
        not section_keys.issubset(report)
        or not set(report).issubset(allowed_keys)
        or (
          "_metering" in report
          and not _is_metering(
            report["_metering"],
            expected_model=self.groq_model,
          )
        )
      ):
        return False

    structurally_valid = (
      _is_entrepreneur(report["entrepreneur"])
      and _is_venture(report["venture"])
      and _is_alignment(report["alignment"])
      and _is_readiness(report["readiness"])
    )
    if not structurally_valid or user_id is None:
      return structurally_valid

    # Apply the evidence-aware policy to both fresh provider results and cache
    # reads. Otherwise a previously stored response could bypass the current
    # claim and professional-advice boundary.
    try:
      from src.services.mvp_policies import AIBoundaryPolicy

      decision = AIBoundaryPolicy().evaluate_generated_action(
        user_id=int(user_id),
        action_payload=report,
        # Insights aggregate assessments across phases and do not yet carry a
        # canonical Venture id. Never guess an evidence scope; without that
        # association, evidence-backed validation claims are blocked.
        venture_id=None,
      )
    except Exception as exc:
      logger.error(
        "[InsightsReport] AI boundary evaluation unavailable "
        "error_type=%s",
        type(exc).__name__,
      )
      return False

    if not isinstance(decision, dict) or decision.get("allowed") is not True:
      logger.warning(
        "[InsightsReport] generated report blocked by AI boundary "
        "violations=%s",
        (decision or {}).get("violations", [])
        if isinstance(decision, dict)
        else ["invalid_policy_result"],
      )
      return False
    return True

  @staticmethod
  def _fallback_report() -> dict:
    """Internal no-result marker; callers must return a non-success response."""
    return {"_fallback": True}


def _now_iso() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()
