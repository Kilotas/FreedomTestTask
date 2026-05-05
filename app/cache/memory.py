import time
from typing import Any


class MemoryCache:
    def __init__(self, default_ttl: int = 300) -> None:
        self._default_ttl = default_ttl
        self._store: dict[str, tuple[Any, float]] = {}   # key → (value, expire_at)
        self._tags: dict[str, set[str]] = {}             # tag → set[key]

    async def get(self, key: str) -> Any | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        value, expire_at = entry
        if time.monotonic() > expire_at:
            del self._store[key]
            return None
        return value

    async def set(self, key: str, value: Any, ttl: int | None = None, tags: list[str] | None = None) -> None:
        expire_at = time.monotonic() + (ttl or self._default_ttl)
        self._store[key] = (value, expire_at)
        for tag in (tags or []):
            self._tags.setdefault(tag, set()).add(key)

    async def delete(self, key: str) -> None:
        self._store.pop(key, None)

    async def delete_by_tag(self, tag: str) -> None:
        keys = self._tags.pop(tag, set())
        for key in keys:
            self._store.pop(key, None)

    async def clear(self) -> None:
        self._store.clear()
        self._tags.clear()
