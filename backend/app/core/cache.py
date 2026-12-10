import json
import time
from typing import Any, Dict, Optional, Tuple

from app.core.config import settings

try:
    import redis
except ImportError:  # pragma: no cover
    redis = None


class CacheService:
    """Redis cache with automatic in-memory TTL fallback when Redis is unavailable."""

    def __init__(self) -> None:
        self._memory: Dict[str, Tuple[float, str]] = {}
        self._client = None
        if redis is not None:
            try:
                client = redis.Redis.from_url(
                    settings.REDIS_URL,
                    decode_responses=True,
                    socket_connect_timeout=0.5,
                    socket_timeout=0.5,
                )
                client.ping()
                self._client = client
            except Exception:
                self._client = None

    @property
    def backend_name(self) -> str:
        return "redis" if self._client is not None else "in_memory_fallback"

    def get_json(self, key: str) -> Optional[Any]:
        if self._client is not None:
            try:
                raw = self._client.get(key)
                return json.loads(raw) if raw else None
            except Exception:
                pass
        entry = self._memory.get(key)
        if not entry:
            return None
        expires_at, raw = entry
        if time.time() > expires_at:
            self._memory.pop(key, None)
            return None
        return json.loads(raw)

    def set_json(self, key: str, value: Any, ttl_seconds: int = 300) -> None:
        raw = json.dumps(value, default=str)
        if self._client is not None:
            try:
                self._client.setex(key, ttl_seconds, raw)
                return
            except Exception:
                pass
        self._memory[key] = (time.time() + ttl_seconds, raw)


cache = CacheService()
