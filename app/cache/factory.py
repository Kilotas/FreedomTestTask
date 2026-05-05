from redis.asyncio import Redis

from app.cache.memory import MemoryCache
from app.cache.multilevel import MultiLevelCache
from app.cache.protocols import ICache
from app.cache.redis_cache import RedisCache
from app.config import get_settings

_cache: ICache | None = None
_redis: Redis | None = None


def init_cache(use_redis: bool = False, redis_url: str | None = None) -> ICache:
    global _cache, _redis
    settings = get_settings()
    ttl = settings.cache_ttl
    l1 = MemoryCache(default_ttl=ttl)

    if use_redis:
        _redis = Redis.from_url(redis_url or settings.redis_url, decode_responses=True)
        l2 = RedisCache(_redis, default_ttl=ttl)
        _cache = MultiLevelCache(l1, l2, default_ttl=ttl)
    else:
        _cache = l1

    return _cache


def get_redis() -> Redis | None:
    return _redis


def get_cache_service() -> ICache:
    if _cache is None:
        raise RuntimeError("Cache is not initialized. Call init_cache() first.")
    return _cache


async def close_cache() -> None:
    global _redis
    if _redis is not None:
        await _redis.aclose()
        _redis = None
