"""Atomic privacy controls for founder-derived Redis cache entries.

Every personal cache family shares one durable per-user erasure fence. Cache
reads and publications consult that fence in the same Redis operation so an
in-flight request cannot republish personal data after account erasure begins.
"""
from __future__ import annotations

import json
import logging
from collections.abc import Iterable
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)

_ERASURE_FENCE_PREFIX = "insights:erasure"


class PersonalCacheState(str, Enum):
    """Privacy-boundary state returned by atomic cache operations."""

    AVAILABLE = "available"
    FENCED = "fenced"
    UNAVAILABLE = "unavailable"


def personal_cache_erasure_fence_key(user_id: int) -> str:
    """Return the existing durable erasure-fence key for one founder."""
    return f"{_ERASURE_FENCE_PREFIX}:{int(user_id)}"


def dashboard_summary_cache_key(user_id: int) -> str:
    """Return the owner-specific executive-summary cache key."""
    return f"dashboard:executive_summary:{int(user_id)}"


def read_fenced_json_cache(
    redis_client,
    *,
    user_id: int,
    cache_key: str,
) -> tuple[PersonalCacheState, Any | None]:
    """Read JSON and distinguish a miss, erasure fence, and cache failure.

    ``AVAILABLE`` with ``None`` is a normal cache miss. ``FENCED`` means account
    erasure has started. ``UNAVAILABLE`` means the privacy boundary could not
    be verified and callers must not return personal cached or generated data.
    """
    if redis_client is None:
        return PersonalCacheState.UNAVAILABLE, None
    try:
        result = redis_client.eval(
            """
            if redis.call('EXISTS', KEYS[1]) == 1 then
              return {0, false}
            end
            local value = redis.call('GET', KEYS[2])
            return {1, value or false}
            """,
            2,
            personal_cache_erasure_fence_key(user_id),
            cache_key,
        )
        if not isinstance(result, (list, tuple)) or len(result) != 2:
            return PersonalCacheState.UNAVAILABLE, None
        state = int(result[0])
        if state == 0:
            return PersonalCacheState.FENCED, None
        if state != 1:
            return PersonalCacheState.UNAVAILABLE, None
        raw = result[1]
        if not raw:
            return PersonalCacheState.AVAILABLE, None
        try:
            return PersonalCacheState.AVAILABLE, json.loads(raw)
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            logger.warning(
                "[PersonalCache] invalid cache entry error_type=%s",
                type(exc).__name__,
            )
            return PersonalCacheState.AVAILABLE, None
    except (TypeError, ValueError) as exc:
        logger.warning(
            "[PersonalCache] invalid cache boundary response error_type=%s",
            type(exc).__name__,
        )
        return PersonalCacheState.UNAVAILABLE, None
    except Exception as exc:
        logger.warning(
            "[PersonalCache] cache read failed error_type=%s",
            type(exc).__name__,
        )
        return PersonalCacheState.UNAVAILABLE, None


def write_fenced_json_cache(
    redis_client,
    *,
    user_id: int,
    cache_key: str,
    data: Any,
    ttl_seconds: int,
) -> PersonalCacheState:
    """Publish JSON and distinguish an erasure fence from cache failure."""
    if redis_client is None:
        return PersonalCacheState.UNAVAILABLE
    try:
        written = redis_client.eval(
            """
            if redis.call('EXISTS', KEYS[1]) == 1 then
              return 0
            end
            redis.call('SETEX', KEYS[2], ARGV[1], ARGV[2])
            return 1
            """,
            2,
            personal_cache_erasure_fence_key(user_id),
            cache_key,
            int(ttl_seconds),
            json.dumps(data),
        )
        state = int(written)
        if state == 1:
            return PersonalCacheState.AVAILABLE
        if state == 0:
            return PersonalCacheState.FENCED
        return PersonalCacheState.UNAVAILABLE
    except (TypeError, ValueError) as exc:
        logger.warning(
            "[PersonalCache] cache serialization failed error_type=%s",
            type(exc).__name__,
        )
        return PersonalCacheState.UNAVAILABLE
    except Exception as exc:
        logger.warning(
            "[PersonalCache] cache publication failed error_type=%s",
            type(exc).__name__,
        )
        return PersonalCacheState.UNAVAILABLE


def fence_and_delete_personal_caches(
    redis_client,
    *,
    user_id: int,
    exact_keys: Iterable[str] = (),
    key_patterns: Iterable[str] = (),
) -> bool:
    """Persist the privacy fence, then remove only this founder's cache keys."""
    if not redis_client:
        return False
    try:
        fence_written = redis_client.set(
            personal_cache_erasure_fence_key(user_id),
            "1",
        )
        if fence_written is not True:
            logger.error("[PersonalCache] erasure fence was not persisted")
            return False

        for cache_key in exact_keys:
            redis_client.delete(cache_key)
        for pattern in key_patterns:
            for cache_key in redis_client.scan_iter(pattern):
                redis_client.delete(cache_key)
        return True
    except Exception as exc:
        logger.error(
            "[PersonalCache] erasure failed error_type=%s",
            type(exc).__name__,
        )
        return False
