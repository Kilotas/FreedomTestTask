import json
from typing import Any

from redis.asyncio import Redis


class RedisCache:
    def __init__(self, redis: Redis, default_ttl: int = 300) -> None:
        self._redis = redis
        self._default_ttl = default_ttl

    async def get(self, key: str) -> Any | None:
        raw = await self._redis.get(key)
        if raw is None:
            return None
        return json.loads(raw)

    async def set(self, key: str, value: Any, ttl: int | None = None, tags: list[str] | None = None) -> None:
        ttl = ttl or self._default_ttl
        pipe = self._redis.pipeline()
        pipe.set(key, json.dumps(value), ex=ttl)
        for tag in (tags or []):
            tag_key = f"tag:{tag}"
            pipe.sadd(tag_key, key)
            pipe.expire(tag_key, ttl)
        await pipe.execute()

    async def delete(self, key: str) -> None:
        await self._redis.delete(key)

    async def delete_by_tag(self, tag: str) -> None:
        tag_key = f"tag:{tag}"
        keys = await self._redis.smembers(tag_key)
        if keys:
            pipe = self._redis.pipeline()
            pipe.delete(*keys)
            pipe.delete(tag_key)
            await pipe.execute()

    async def clear(self) -> None:
        await self._redis.flushdb()
