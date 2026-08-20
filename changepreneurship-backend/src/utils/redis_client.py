import os
import json
import logging

logger = logging.getLogger(__name__)

_redis_client = None
REDIS_CONNECT_TIMEOUT_SECONDS = 3
REDIS_SOCKET_TIMEOUT_SECONDS = 6

def get_redis():
    """Legacy function name for backwards compatibility."""
    return get_redis_client()

def get_redis_client():
    """Get Redis client instance if available, otherwise return None."""
    global _redis_client
    if _redis_client is None:
        url = os.environ.get("REDIS_URL")
        if not url:
            logger.debug("[Redis] REDIS_URL not set, skipping Redis connection")
            return None
        try:
            import redis
            _redis_client = redis.Redis.from_url(
                url,
                decode_responses=True,
                socket_connect_timeout=REDIS_CONNECT_TIMEOUT_SECONDS,
                socket_timeout=REDIS_SOCKET_TIMEOUT_SECONDS,
            )
            # simple ping test
            _redis_client.ping()
            logger.info("[Redis] Connected")
        except ImportError:
            logger.warning("[Redis] redis package not installed (pip install redis)")
            _redis_client = None
        except Exception as exc:
            logger.warning("[Redis] Connection failed: %s", type(exc).__name__)
            _redis_client = None
    return _redis_client

def cache_session(token: str, user_id: int, ttl_seconds: int = 60 * 60 * 24 * 30):
    client = get_redis()
    if not client:
        return False
    try:
        client.set(f"session:{token}", user_id, ex=ttl_seconds)
        return True
    except Exception as exc:
        logger.warning(
            "[Redis] cache_session failed (error_type=%s)",
            type(exc).__name__,
        )
        return False

def get_session_user(token: str):
    client = get_redis()
    if not client:
        return None
    try:
        val = client.get(f"session:{token}")
        if val is None:
            return None
        return int(val)
    except Exception as exc:
        logger.warning(
            "[Redis] get_session_user failed (error_type=%s)",
            type(exc).__name__,
        )
        return None

def delete_session_cache(token: str) -> bool:
    """Best-effort removal of a cached session mapping."""
    client = get_redis()
    if not client:
        return False
    try:
        client.delete(f"session:{token}")
        return True
    except Exception as exc:
        logger.warning(
            "[Redis] delete_session_cache failed (error_type=%s)",
            type(exc).__name__,
        )
        return False

# -------------------- Generic JSON/object caching helpers --------------------

def cache_json(key: str, data, ttl_seconds: int = 60 * 5) -> bool:
    """Cache arbitrary JSON-serialisable data under a namespaced key.

    Args:
        key: cache key WITHOUT namespace prefix (we add 'json:').
        data: python object serialisable by json.dumps
        ttl_seconds: expiration (default 5 minutes)
    Returns: True if cached, False otherwise
    """
    client = get_redis()
    if not client:
        return False
    try:
        payload = json.dumps(data, ensure_ascii=False)
        client.set(f"json:{key}", payload, ex=ttl_seconds)
        return True
    except Exception:
        return False

def get_cached_json(key: str):
    """Retrieve cached JSON object (or None)."""
    client = get_redis()
    if not client:
        return None
    try:
        raw = client.get(f"json:{key}")
        if raw is None:
            return None
        return json.loads(raw)
    except Exception:
        return None
