"""
LLM Response Cache - reduces API costs by caching responses keyed by prompt hash.
Uses Redis if available, falls back to in-memory dict.
"""
import hashlib
import json
import logging
import os
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)


class LLMCache:
    """Cache LLM responses to reduce API calls and costs."""
    
    def __init__(self):
        self.enabled = os.getenv("LLM_CACHE_ENABLED", "true").lower() == "true"
        self.ttl_seconds = int(os.getenv("LLM_CACHE_TTL_SECONDS", "86400"))  # 24h default
        self.redis_client = None
        self.memory_cache: Dict[str, Any] = {}
        
        # Try Redis first
        if self.enabled:
            try:
                from src.utils.redis_client import get_redis_client
                self.redis_client = get_redis_client()
                logger.info("[LLM Cache] Using Redis backend")
            except Exception as exc:
                logger.warning(
                    "[LLM Cache] Redis unavailable; using in-memory cache "
                    "(error_type=%s)",
                    type(exc).__name__,
                )
    
    def _generate_key(self, provider: str, model: str, prompt: str, system: Optional[str]) -> str:
        """Generate cache key from request parameters."""
        content = f"{provider}:{model}:{system or ''}:{prompt}"
        hash_obj = hashlib.sha256(content.encode('utf-8'))
        return f"llm:cache:{hash_obj.hexdigest()[:16]}"
    
    def get(self, provider: str, model: str, prompt: str, system: Optional[str] = None) -> Optional[str]:
        """Retrieve cached response if available."""
        if not self.enabled:
            return None
        
        key = self._generate_key(provider, model, prompt, system)
        
        try:
            if self.redis_client:
                cached = self.redis_client.get(key)
                if cached:
                    data = json.loads(cached)
                    logger.debug("[LLM Cache] HIT (Redis)")
                    return data.get("response")
            else:
                cached = self.memory_cache.get(key)
                if cached:
                    logger.debug("[LLM Cache] HIT (memory)")
                    return cached.get("response")
        except Exception as exc:
            logger.warning(
                "[LLM Cache] Retrieval failed (error_type=%s)",
                type(exc).__name__,
            )
        
        logger.debug("[LLM Cache] MISS")
        return None
    
    def set(
        self,
        provider: str,
        model: str,
        prompt: str,
        system: Optional[str],
        response: str,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """Store response in cache."""
        if not self.enabled or not response:
            return
        
        key = self._generate_key(provider, model, prompt, system)
        
        try:
            data = {
                "response": response,
                "provider": provider,
                "model": model,
                "metadata": metadata or {}
            }
            
            if self.redis_client:
                self.redis_client.setex(
                    key,
                    self.ttl_seconds,
                    json.dumps(data, ensure_ascii=False)
                )
                logger.debug("[LLM Cache] SET (Redis)")
            else:
                self.memory_cache[key] = data
                logger.debug("[LLM Cache] SET (memory)")
        except Exception as exc:
            logger.warning(
                "[LLM Cache] Storage failed (error_type=%s)",
                type(exc).__name__,
            )
    
    def invalidate(self, provider: str, model: str, prompt: str, system: Optional[str] = None):
        """Remove a specific cached response."""
        if not self.enabled:
            return
        
        key = self._generate_key(provider, model, prompt, system)
        
        try:
            if self.redis_client:
                self.redis_client.delete(key)
            else:
                self.memory_cache.pop(key, None)
            logger.debug("[LLM Cache] Invalidated key")
        except Exception as exc:
            logger.warning(
                "[LLM Cache] Invalidation failed (error_type=%s)",
                type(exc).__name__,
            )
    
    def clear_all(self):
        """Clear all cached LLM responses."""
        if not self.enabled:
            return
        
        try:
            if self.redis_client:
                # Delete all keys matching llm:cache:*
                pattern = "llm:cache:*"
                cursor = 0
                while True:
                    cursor, keys = self.redis_client.scan(cursor, match=pattern, count=100)
                    if keys:
                        self.redis_client.delete(*keys)
                    if cursor == 0:
                        break
                logger.info("[LLM Cache] Cleared all Redis cache entries")
            else:
                self.memory_cache.clear()
                logger.info("[LLM Cache] Cleared all memory cache entries")
        except Exception as exc:
            logger.warning(
                "[LLM Cache] Clear failed (error_type=%s)",
                type(exc).__name__,
            )
