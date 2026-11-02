import os
import json
import logging
import math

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
            from redis.backoff import NoBackoff
            from redis.retry import Retry

            client = redis.Redis.from_url(
                url,
                decode_responses=True,
                # Queue commands may have committed before a reply is lost.
                # Surface uncertainty to caller recovery; never silently replay.
                retry=Retry(NoBackoff(), 0),
                # Preserve the wire protocol and response shapes used by Redis 5.
                protocol=2,
                legacy_responses=True,
                socket_connect_timeout=REDIS_CONNECT_TIMEOUT_SECONDS,
                socket_timeout=REDIS_SOCKET_TIMEOUT_SECONDS,
            )
            # redis-py gives URL query options precedence over keyword arguments.
            # Inspect the effective pool before any connection, preserving its
            # host, credentials, DB and TLS configuration without logging them.
            config = client.connection_pool.connection_kwargs
            decode_responses = config.get("decode_responses")
            decode_is_true = decode_responses is True or (
                isinstance(decode_responses, str)
                and decode_responses.lower() in {"true", "yes", "1"}
            )
            retries = (config.get("retry"), client.get_retry())
            timeouts = (
                (config.get("socket_connect_timeout"), REDIS_CONNECT_TIMEOUT_SECONDS),
                (config.get("socket_timeout"), REDIS_SOCKET_TIMEOUT_SECONDS),
            )
            policy_matches = (
                type(config.get("protocol")) is int
                and config["protocol"] == 2
                and config.get("legacy_responses") is True
                and decode_is_true
                and all(
                    type(value) in (int, float)
                    and math.isfinite(value) and value == expected
                    for value, expected in timeouts
                )
                and all(
                    isinstance(retry, Retry)
                    and type(retry.get_retries()) is int
                    and retry.get_retries() == 0
                    for retry in retries
                )
            )
            if not policy_matches:
                client.close()
                raise ValueError("Redis URL conflicts with the shared connection policy")
            # simple ping test
            client.ping()
            # Never expose an unvalidated or not-yet-connected client to callers.
            _redis_client = client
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
