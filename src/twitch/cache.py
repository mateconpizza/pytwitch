# cache.py

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from time import monotonic
from typing import TYPE_CHECKING
from typing import TypeVar
from typing import cast

if TYPE_CHECKING:
    from collections.abc import Awaitable
    from collections.abc import Callable
    from collections.abc import Hashable

T = TypeVar('T')

TTL_SHORT = 30
TTL_LONG = 300
TTL_LONGER = 600


@dataclass(slots=True)
class CacheEntry:
    value: object
    expires_at: float


class AsyncTTLCache:
    def __init__(self) -> None:
        self._entries: dict[Hashable, CacheEntry] = {}
        self._locks: dict[Hashable, asyncio.Lock] = {}

    async def get_or_set(
        self,
        key: Hashable,
        loader: Callable[[], Awaitable[T]],
        *,
        ttl: float = 30,
    ) -> T:
        lock = self._locks.setdefault(key, asyncio.Lock())

        async with lock:
            entry = self._entries.get(key)

            if entry and entry.expires_at > monotonic():
                return cast('T', entry.value)

            value = await loader()

            self._entries[key] = CacheEntry(
                value=value,
                expires_at=monotonic() + ttl,
            )
            return value

    def invalidate(self, key: Hashable) -> None:
        self._entries.pop(key, None)

    def clear(self) -> None:
        self._entries.clear()
