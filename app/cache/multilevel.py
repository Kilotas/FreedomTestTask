from typing import Any

from app.cache.protocols import ICache

L1_TTL_FRACTION = 0.2


class MultiLevelCache:
    """
    Write-Through: set() пишет сразу в L1 и L2.
    Read: сначала L1, при промахе — L2, результат заносится в L1.
    Tag invalidation: удаляет ключи в обоих уровнях.
    """

    def __init__(self, l1: ICache, l2: ICache, default_ttl: int = 300) -> None:
        self._l1 = l1
        self._l2 = l2
        self._default_ttl = default_ttl

    async def get(self, key: str) -> Any | None:
        value = await self._l1.get(key)
        if value is not None:
            return value

        value = await self._l2.get(key)
        if value is not None:
            l1_ttl = max(1, int(self._default_ttl * L1_TTL_FRACTION))
            await self._l1.set(key, value, ttl=l1_ttl)
        return value

    async def set(self, key: str, value: Any, ttl: int | None = None, tags: list[str] | None = None) -> None:
        ttl = ttl or self._default_ttl
        l1_ttl = max(1, int(ttl * L1_TTL_FRACTION))
        await self._l1.set(key, value, ttl=l1_ttl, tags=tags)
        await self._l2.set(key, value, ttl=ttl, tags=tags)

    async def delete(self, key: str) -> None:
        await self._l1.delete(key)
        await self._l2.delete(key)

    async def delete_by_tag(self, tag: str) -> None:
        await self._l1.delete_by_tag(tag)
        await self._l2.delete_by_tag(tag)

    async def clear(self) -> None:
        await self._l1.clear()
        await self._l2.clear()
