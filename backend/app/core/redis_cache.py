"""Redis caching layer for external problem payloads and provider responses."""

from __future__ import annotations

import json
from typing import Any

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.configuration import get_application_settings


class RedisProblemCache:
    """Async Redis client wrapper with structured JSON serialization and graceful degradation."""

    def __init__(self, redis_url: str | None = None, default_ttl_seconds: int | None = None) -> None:
        settings = get_application_settings()
        self._redis_url = redis_url or settings.redis_url
        self._default_ttl_seconds = (
            default_ttl_seconds
            if default_ttl_seconds is not None
            else settings.redis_cache_ttl_seconds
        )
        self._redis_client: Redis | None = None

    async def connect(self) -> None:
        """Initialize the Redis connection handle."""

        if self._redis_client is None:
            self._redis_client = Redis.from_url(
                self._redis_url,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=2.0,
                socket_timeout=2.0,
            )

    async def close(self) -> None:
        """Close the active Redis client cleanly."""

        if self._redis_client is not None:
            await self._redis_client.aclose()
            self._redis_client = None

    async def check_connectivity(self) -> tuple[bool, str]:
        """Probe Redis responsiveness using PING."""

        try:
            await self.connect()
            assert self._redis_client is not None
            pong_response = await self._redis_client.ping()
            return bool(pong_response), "Redis cache connection healthy"
        except (RedisError, OSError) as redis_error:
            return False, f"Redis unreachable: {redis_error}"

    async def get_json_payload(self, cache_key: str) -> Any | None:
        """Retrieve and deserialize a JSON payload from Redis, returning None on miss or outage."""

        try:
            await self.connect()
            assert self._redis_client is not None
            raw_value = await self._redis_client.get(cache_key)
            if raw_value is None:
                return None
            return json.loads(raw_value)
        except (RedisError, OSError, json.JSONDecodeError):
            return None

    async def set_json_payload(
        self,
        cache_key: str,
        payload: Any,
        ttl_seconds: int | None = None,
    ) -> bool:
        """Serialize and store a JSON payload in Redis with an explicit TTL."""

        effective_ttl = ttl_seconds if ttl_seconds is not None else self._default_ttl_seconds
        try:
            await self.connect()
            assert self._redis_client is not None
            serialized_payload = json.dumps(payload, default=str)
            await self._redis_client.set(cache_key, serialized_payload, ex=effective_ttl)
            return True
        except (RedisError, OSError, TypeError):
            return False

    async def delete_key(self, cache_key: str) -> None:
        """Invalidate a single cache key."""

        try:
            await self.connect()
            assert self._redis_client is not None
            await self._redis_client.delete(cache_key)
        except (RedisError, OSError):
            return

    async def delete_by_prefix(self, key_prefix: str) -> int:
        """Delete all cache keys matching a given prefix."""

        deleted_count = 0
        try:
            await self.connect()
            assert self._redis_client is not None
            matching_keys: list[str] = []
            async for discovered_key in self._redis_client.scan_iter(match=f"{key_prefix}*"):
                matching_keys.append(discovered_key)
            if matching_keys:
                deleted_count = int(await self._redis_client.delete(*matching_keys))
        except (RedisError, OSError):
            return 0
        return deleted_count


shared_redis_cache = RedisProblemCache()
